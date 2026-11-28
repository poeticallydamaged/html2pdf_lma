# html2pdf_lma
# HTML2PDF Desktop

A cross-platform Python desktop application that converts local `.html` and `.htm`
files to PDFs with Qt WebEngine.

## Setup

Requires Python 3.10 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

On Windows:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

## Run the smoke test

```bash
QT_QPA_PLATFORM=offscreen QTWEBENGINE_DISABLE_SANDBOX=1 python test_converter.py
```

The test creates a temporary HTML document with CSS Grid, a table, and a
Base64 image, then verifies that a non-empty `%PDF` file is produced beside it.

## Build with PyInstaller

```bash
python -m pip install pyinstaller
pyinstaller --windowed --onedir --name HTML2PDF main.py
```

The `--onedir` format is recommended for QtWebEngine applications because
`--onefile` executables can introduce slower startup and extraction issues.