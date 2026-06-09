#!/usr/bin/env python3
"""
RedTape - Automated PDF Form Filler CLI Tool

Reads a YAML configuration file and fills multiple PDF forms with
text data and signature images at configurable positions.
"""

import os
import sys
import shutil
import click
import yaml
import fitz  # PyMuPDF


# ── Helpers ────────────────────────────────────────────────────────────────────

def load_config(config_path: str) -> dict:
    """Load and validate the YAML configuration file."""
    if not os.path.isfile(config_path):
        raise click.ClickException(f"Configuration file not found: {config_path}")
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    if not config:
        raise click.ClickException("Configuration file is empty.")
    if "pdfs" not in config:
        raise click.ClickException("Configuration must contain a 'pdfs' section.")
    return config


def resolve_value(value: str, global_data: dict) -> str:
    """
    Resolve template placeholders in a value string.

    Supports ``{{key}}`` syntax that pulls from the global_data dict,
    as well as plain literal strings.
    """
    if not isinstance(value, str):
        return str(value)
    for key, val in global_data.items():
        value = value.replace(f"{{{{{key}}}}}", str(val))
    return value


def add_text_to_page(page: fitz.Page, text_entry: dict, global_data: dict):
    """Insert a single text element onto a PDF page."""
    raw_value = text_entry.get("value", "")
    text = resolve_value(raw_value, global_data)
    x = float(text_entry.get("x", 0))
    y = float(text_entry.get("y", 0))
    font_size = float(text_entry.get("font_size", 11))
    font_name = text_entry.get("font", "helv")
    color_hex = text_entry.get("color", "#000000").lstrip("#")
    r = int(color_hex[0:2], 16) / 255
    g = int(color_hex[2:4], 16) / 255
    b = int(color_hex[4:6], 16) / 255

    # fitz uses bottom-left origin for text insertion via insert_text
    point = fitz.Point(x, y)
    page.insert_text(
        point,
        text,
        fontsize=font_size,
        fontname=font_name,
        color=(r, g, b),
    )


def add_image_to_page(page: fitz.Page, img_entry: dict, base_dir: str):
    """Insert a single image onto a PDF page."""
    img_path = img_entry.get("path", "")
    if not os.path.isabs(img_path):
        img_path = os.path.join(base_dir, img_path)
    if not os.path.isfile(img_path):
        raise click.ClickException(f"Image file not found: {img_path}")

    x = float(img_entry.get("x", 0))
    y = float(img_entry.get("y", 0))
    width = float(img_entry.get("width", 100))
    height = float(img_entry.get("height", 50))

    rect = fitz.Rect(x, y, x + width, y + height)
    page.insert_image(rect, filename=img_path)


def process_pdf(pdf_cfg: dict, global_data: dict, input_dir: str,
                output_dir: str, base_dir: str, dry_run: bool):
    """Process a single PDF according to its configuration block."""
    filename = pdf_cfg.get("filename")
    if not filename:
        raise click.ClickException("Each PDF entry must have a 'filename' key.")

    src_path = os.path.join(input_dir, filename)
    if not os.path.isfile(src_path):
        raise click.ClickException(f"PDF not found: {src_path}")

    output_filename = pdf_cfg.get("output_filename", filename)
    dst_path = os.path.join(output_dir, output_filename)

    click.echo(f"  📄 Processing: {filename}")

    if dry_run:
        click.echo(f"     [dry-run] Would write to: {dst_path}")
        texts = pdf_cfg.get("texts", [])
        images = pdf_cfg.get("images", [])
        for t in texts:
            resolved = resolve_value(t.get("value", ""), global_data)
            click.echo(f"     [dry-run] Text on page {t.get('page', 0)}: "
                       f"\"{resolved}\" at ({t.get('x')}, {t.get('y')})")
        for img in images:
            click.echo(f"     [dry-run] Image on page {img.get('page', 0)}: "
                       f"{img.get('path')} at ({img.get('x')}, {img.get('y')}) "
                       f"size {img.get('width')}x{img.get('height')}")
        return

    doc = fitz.open(src_path)

    # ── Insert texts ──
    for text_entry in pdf_cfg.get("texts", []):
        page_num = int(text_entry.get("page", 0))
        if page_num < 0 or page_num >= len(doc):
            click.echo(f"     ⚠️  Skipping text: page {page_num} out of range "
                       f"(0-{len(doc) - 1})")
            continue
        page = doc[page_num]
        add_text_to_page(page, text_entry, global_data)
        resolved = resolve_value(text_entry.get("value", ""), global_data)
        click.echo(f"     ✏️  Added text \"{resolved}\" on page {page_num}")

    # ── Insert images ──
    for img_entry in pdf_cfg.get("images", []):
        page_num = int(img_entry.get("page", 0))
        if page_num < 0 or page_num >= len(doc):
            click.echo(f"     ⚠️  Skipping image: page {page_num} out of range "
                       f"(0-{len(doc) - 1})")
            continue
        page = doc[page_num]
        add_image_to_page(page, img_entry, base_dir)
        click.echo(f"     🖼️  Added image \"{img_entry.get('path')}\" on page {page_num}")

    doc.save(dst_path)
    doc.close()
    click.echo(f"     ✅ Saved: {dst_path}")


# ── CLI ────────────────────────────────────────────────────────────────────────

@click.group()
@click.version_option(version="1.0.0", prog_name="redtape")
def cli():
    """
    RedTape — Automated PDF Form Filler.

    Fill multiple PDF formularies with text and signature images
    using a YAML configuration file.
    """


@cli.command()
@click.option("-c", "--config", "config_path", default="config.yaml",
              show_default=True, help="Path to the YAML configuration file.")
@click.option("-i", "--input-dir", "input_dir", default="input",
              show_default=True, help="Directory containing the source PDFs.")
@click.option("-o", "--output-dir", "output_dir", default="output",
              show_default=True, help="Directory where filled PDFs are saved.")
@click.option("--dry-run", is_flag=True, default=False,
              help="Preview changes without modifying any files.")
def fill(config_path, input_dir, output_dir, dry_run):
    """Fill PDF forms using the configuration file."""
    config = load_config(config_path)
    global_data = config.get("global_data", {})
    base_dir = os.path.dirname(os.path.abspath(config_path))

    os.makedirs(output_dir, exist_ok=True)

    click.echo()
    click.echo("━" * 60)
    click.echo("  🔖  RedTape — PDF Form Filler")
    click.echo("━" * 60)
    click.echo(f"  Config  : {config_path}")
    click.echo(f"  Input   : {input_dir}")
    click.echo(f"  Output  : {output_dir}")
    if dry_run:
        click.echo("  Mode    : DRY RUN (no files will be modified)")
    click.echo("━" * 60)
    click.echo()

    pdf_configs = config.get("pdfs", [])
    click.echo(f"  Found {len(pdf_configs)} PDF(s) to process.\n")

    for pdf_cfg in pdf_configs:
        process_pdf(pdf_cfg, global_data, input_dir, output_dir, base_dir, dry_run)
        click.echo()

    click.echo("━" * 60)
    click.echo("  🎉 Done!")
    click.echo("━" * 60)


@cli.command()
@click.option("-i", "--input-dir", "input_dir", default="input",
              show_default=True, help="Directory containing the source PDFs.")
def inspect(input_dir):
    """Inspect PDFs in the input directory to help build the config.

    Shows page count, page dimensions, and existing text positions
    for each PDF — useful for figuring out where to place your
    text and images.
    """
    if not os.path.isdir(input_dir):
        raise click.ClickException(f"Input directory not found: {input_dir}")

    pdf_files = sorted(f for f in os.listdir(input_dir) if f.lower().endswith(".pdf"))
    if not pdf_files:
        click.echo("No PDF files found in the input directory.")
        return

    click.echo()
    click.echo("━" * 60)
    click.echo("  🔍 RedTape — PDF Inspector")
    click.echo("━" * 60)
    click.echo()

    for filename in pdf_files:
        filepath = os.path.join(input_dir, filename)
        doc = fitz.open(filepath)
        click.echo(f"  📄 {filename}")
        click.echo(f"     Pages: {len(doc)}")
        for i, page in enumerate(doc):
            rect = page.rect
            click.echo(f"     Page {i}: {rect.width:.1f} x {rect.height:.1f} pts")
        click.echo()
        doc.close()


@cli.command()
@click.option("-c", "--config", "config_path", default="config.yaml",
              show_default=True, help="Path to the YAML configuration file.")
@click.option("-i", "--input-dir", "input_dir", default="input",
              show_default=True, help="Directory containing the source PDFs.")
def check(config_path, input_dir):
    """Verify that input PDFs match the configuration.

    Cross-references the filenames declared in the config against the
    files actually present in the input directory, reporting any
    mismatches or missing files.
    """
    config = load_config(config_path)
    pdf_configs = config.get("pdfs", [])

    if not os.path.isdir(input_dir):
        raise click.ClickException(f"Input directory not found: {input_dir}")

    actual_files = set(
        f for f in os.listdir(input_dir) if f.lower().endswith(".pdf")
    )
    expected_files = {
        cfg.get("filename"): cfg.get("description", "")
        for cfg in pdf_configs
        if cfg.get("filename")
    }

    click.echo()
    click.echo("━" * 60)
    click.echo("  🔎 RedTape — Config / Input Check")
    click.echo("━" * 60)
    click.echo(f"  Config    : {config_path}")
    click.echo(f"  Input dir : {input_dir}")
    click.echo(f"  Expected  : {len(expected_files)} PDF(s)")
    click.echo(f"  Found     : {len(actual_files)} PDF(s)")
    click.echo("━" * 60)
    click.echo()

    issues = 0

    # ── Check each config entry against actual files ──
    click.echo("  Expected files (from config):")
    for filename, description in expected_files.items():
        desc_label = f" ({description})" if description else ""
        if filename in actual_files:
            click.echo(f"    ✅ {filename}{desc_label}")
        else:
            click.echo(f"    ❌ {filename}{desc_label} — MISSING from input/")
            issues += 1
    click.echo()

    # ── Check for unexpected files in input/ ──
    unexpected = actual_files - set(expected_files.keys())
    if unexpected:
        click.echo("  ⚠️  Unexpected files in input/ (not in config):")
        for f in sorted(unexpected):
            click.echo(f"    ⚠️  {f}")
        click.echo()
        click.echo(
            "     These files may need to be renamed. Expected filenames:"
        )
        for filename, description in expected_files.items():
            if filename not in actual_files:
                desc_label = f" ({description})" if description else ""
                click.echo(f"       → {filename}{desc_label}")
        click.echo()
        issues += len(unexpected)

    # ── Check signature / image files referenced in config ──
    base_dir = os.path.dirname(os.path.abspath(config_path))
    all_images: dict[str, bool] = {}  # path -> exists
    for pdf_cfg in pdf_configs:
        for img in pdf_cfg.get("images", []):
            raw_path = img.get("path", "")
            if raw_path in all_images:
                continue
            abs_path = raw_path
            if not os.path.isabs(abs_path):
                abs_path = os.path.join(base_dir, abs_path)
            all_images[raw_path] = os.path.isfile(abs_path)

    if all_images:
        click.echo("  Signature / image files (from config):")
        for path, exists in sorted(all_images.items()):
            if exists:
                click.echo(f"    ✅ {path}")
            else:
                click.echo(f"    ❌ {path} — MISSING")
                issues += 1
        click.echo()

    # ── Summary ──
    click.echo("━" * 60)
    if issues == 0:
        click.echo("  ✅ All checks passed! Ready to run 'fill'.")
    else:
        click.echo(f"  ⚠️  {issues} issue(s) found. Fix them before running 'fill'.")
    click.echo("━" * 60)


@cli.command()
@click.argument("output_path", default="config.yaml")
def init(output_path):
    """Generate a starter configuration file.

    Creates a well-documented YAML config template with placeholder
    entries for all 5 PDFs found in the input/ directory.
    """
    if os.path.exists(output_path):
        if not click.confirm(f"'{output_path}' already exists. Overwrite?"):
            click.echo("Aborted.")
            return

    # Try to discover PDFs in input/
    input_dir = "input"
    pdf_files = []
    if os.path.isdir(input_dir):
        pdf_files = sorted(f for f in os.listdir(input_dir) if f.lower().endswith(".pdf"))

    template = _build_config_template(pdf_files)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(template)

    click.echo(f"✅ Config template written to: {output_path}")
    click.echo("   Edit the file to set your data, text positions, and signature images.")


def _build_config_template(pdf_files: list[str]) -> str:
    """Build a YAML config template string."""
    lines = [
        "# ─────────────────────────────────────────────────────────────",
        "# RedTape Configuration File",
        "# ─────────────────────────────────────────────────────────────",
        "#",
        "# global_data: Shared values that can be referenced in text entries",
        "#              using the {{key}} template syntax.",
        "#",
        "# pdfs:        List of PDF files to process. Each entry has:",
        "#   filename:        Source PDF name (must exist in the input dir)",
        "#   description:     Human-readable name of the document (for 'check' cmd)",
        "#   output_filename: (optional) Name for the filled PDF in the output dir",
        "#   texts:           List of text overlays",
        "#     - value:    The text to insert (use {{key}} for global_data values)",
        "#       page:     Page number (0-indexed)",
        "#       x:        X coordinate in points (from left edge)",
        "#       y:        Y coordinate in points (from top edge)",
        "#       font_size: Font size in points (default: 11)",
        "#       font:     Font name (default: helv). Options: helv, tiro, cour, etc.",
        "#       color:    Hex color (default: #000000)",
        "#   images:          List of image overlays (signatures, stamps, etc.)",
        "#     - path:    Path to the image file (relative to config dir or absolute)",
        "#       page:    Page number (0-indexed)",
        "#       x:       X coordinate in points (from left edge)",
        "#       y:       Y coordinate in points (from top edge)",
        "#       width:   Image width in points",
        "#       height:  Image height in points",
        "#",
        "# TIP: Run `python redtape.py inspect` to see page dimensions",
        "#      and figure out the coordinates you need.",
        "# TIP: Run `python redtape.py check` to verify input files match config.",
        "# ─────────────────────────────────────────────────────────────",
        "",
        "global_data:",
        '  full_name: "John Doe"',
        '  id_number: "A12345678"',
        '  date: "2026-05-31"',
        '  email: "john.doe@example.com"',
        '  phone: "+1 555 123 4567"',
        '  address: "123 Main Street, City, Country"',
        '  nationality: "Example"',
        '  passport_number: "P9876543"',
        "",
        "pdfs:",
    ]

    if pdf_files:
        for i, pdf in enumerate(pdf_files):
            lines.append(f"  # ── PDF {i + 1}: {pdf} ──")
            lines.append(f'  - filename: "{pdf}"')
            lines.append(f'    description: "TODO: Full document name (e.g. Designation of Beneficiaries)"')
            lines.append(f'    output_filename: "filled_{pdf}"')
            lines.append("    texts:")
            lines.append('      - value: "{{full_name}}"')
            lines.append("        page: 0")
            lines.append("        x: 150")
            lines.append("        y: 200")
            lines.append("        font_size: 11")
            lines.append('        font: "helv"')
            lines.append('        color: "#000000"')
            lines.append('      - value: "{{date}}"')
            lines.append("        page: 0")
            lines.append("        x: 150")
            lines.append("        y: 250")
            lines.append("        font_size: 11")
            lines.append("    images:")
            lines.append('      - path: "signatures/signature.png"')
            lines.append("        page: 0")
            lines.append("        x: 100")
            lines.append("        y: 600")
            lines.append("        width: 150")
            lines.append("        height: 50")
            lines.append("")
    else:
        lines.append('  - filename: "form1.pdf"')
        lines.append('    description: "Full Document Name"')
        lines.append('    output_filename: "filled_form1.pdf"')
        lines.append("    texts:")
        lines.append('      - value: "{{full_name}}"')
        lines.append("        page: 0")
        lines.append("        x: 150")
        lines.append("        y: 200")
        lines.append("        font_size: 11")
        lines.append('        font: "helv"')
        lines.append('        color: "#000000"')
        lines.append("    images:")
        lines.append('      - path: "signatures/signature.png"')
        lines.append("        page: 0")
        lines.append("        x: 100")
        lines.append("        y: 600")
        lines.append("        width: 150")
        lines.append("        height: 50")

    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    cli()
