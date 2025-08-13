
# PDF Editor (CLI) — Python / PyMuPDF

Features:
- Add text at coordinates (top-left or bottom-left origin)
- Add a signature image with preserved aspect ratio
- Remove text by *phrase* using true PDF **redaction**
- Remove content by rectangle areas (multiple allowed)

## Install
```bash
pip install pymupdf
```

## Usage
Examples:
```bash
# Add text
python pdf_editor.py add-text --in input.pdf --out output.pdf --page 1 --x 72 --y 100 --text "Approved by Shaheed" --fontsize 14

# Add signature
python pdf_editor.py add-signature --in input.pdf --out output.pdf --page 1 --x 350 --y 650 --img signature.png --width 180

# Remove specific phrase everywhere (redact)
python pdf_editor.py redact-text --in input.pdf --out output.pdf --phrase "Confidential" --case-sensitive 0

# Remove by rectangles
python pdf_editor.py redact-rect --in input.pdf --out output.pdf --rect 100,500,300,540 --rect 72,72,250,120
```

**Note:** Coordinates are points (1 pt = 1/72 inch). For bottom-left origin (common in graphics), pass `--origin bottom-left` in `add-text` or `add-signature`.
