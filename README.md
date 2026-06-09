# RedTape

> Helper to repetitive documents

RedTape is a command-line utility designed to automate the tedious process of filling out repetitive PDF forms. By providing a single YAML configuration file with your personal data and defining exact layout positions (X/Y coordinates) for texts and signature images, RedTape injects them directly into multiple target PDFs in one go.

---

## 🛠️ Installation

This project uses [uv](https://github.com/astral-sh/uv), an extremely fast Python package and workflow manager.

1. **Install `uv`** (if you haven't already):
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```
2. **Clone the Repository & Install Dependencies**:
   Navigate to the project root and run:
   ```bash
   uv sync
   ```
   This command automatically creates a virtual environment (`.venv`) and installs the required dependencies (`click`, `PyMuPDF`, `PyYAML`).

---

## 📁 Input Files & Signatures

RedTape expects a specific directory structure for your source documents and signature images.

### 1. Input PDFs
Place your empty PDF forms in the `input/` directory. The project expects **5 input files** :
- `Contract.pdf` — The main employment or services contract.
- `DoB.pdf` — Designation of Beneficiaries form.
- `DoNE.pdf` — Declaration of Non-Employment form.
- `MedicalCertificate.pdf` — Medical Certificate / Fitness for Work form.
- `TOR.pdf` — Terms of Reference document.

### 2. Signature Directory
Create a `signatures/` folder in the project root containing your signature PNG files:
- `signature.png` — Your primary signature image.
- `signature_witness1.png` — Signature image for Witness 1.
- `signature_witness2.png` — Signature image for Witness 2.

---

## ⚙️ Configuration (`config.yaml`)

The core of RedTape's functionality is defined in `config.yaml`. The setup consists of two main steps:

1. **Fill `global_data`**:
   This section houses your global variables (e.g., name, date of birth, address, index number, etc.). These values are reused across different documents using the `{{key}}` syntax.
   ```yaml
   global_data:
     date: "31/MAY/2026"
     full_name: "PETER SCOTT McMILLAN"
     index_number: "1234567"
     email: "peter.mcmillan@example.com"
     # ...
   ```

2. **Adjust Positions inside the `pdfs` Section**:
   For each target document, you can specify text overlays and signature images with custom attributes:
   - `page`: The 0-indexed page number where elements will be added (e.g. `0` for page 1).
   - `x` and `y`: Position coordinates in PDF points (measured from the left edge and top edge respectively).
   - `font_size` / `font` / `color`: Text formatting options.
   - `width` / `height`: Dimensions for signature/image insertions.

   *Example block:*
   ```yaml
   pdfs:
     - filename: "Contract.pdf"
       description: "Contract"
       output_filename: "filled_Contract.pdf"
       texts:
         - value: "{{date}}"
           page: 2
           x: 70
           y: 413
           font_size: 11
       images:
         - path: "signatures/signature.png"
           page: 2
           x: 110
           y: 365
           width: 150
           height: 50
   ```

---

## 🚀 Runtime / How to Run

Use `uv run` to execute command-line operations safely within the project's virtual environment.

### 1. Check Configuration and Environment
Verify if your local config and folders are correctly mapped and all required files are present:
```bash
uv run python redtape.py check
```

### 2. Inspect PDF Page Dimensions
Inspect the dimensions (width/height in PDF points) and page count of your input PDFs to assist in coordinate mapping:
```bash
uv run python redtape.py inspect
```

### 3. Preview Changes (Dry Run)
Simulate the fill operation and print placement details to the terminal without modifying any files:
```bash
uv run python redtape.py fill --dry-run
```

### 4. Fill and Generate the PDFs
Generate the completed PDF forms. The outputs will be stored in the `output/` directory:
```bash
uv run python redtape.py fill
```

### 5. Generate a New Configuration Template
If you wish to bootstrap a fresh YAML configuration:
```bash
uv run python redtape.py init my_new_config.yaml
```
