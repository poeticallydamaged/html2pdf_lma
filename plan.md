# Desktop HTML-to-PDF Converter (Python / PySide6)

## 1. Objective
Build a complete, local, cross-platform desktop application in Python that converts `.html` and `.htm` files into high-fidelity `.pdf` documents via drag-and-drop. All converted `.pdf` files must be saved directly into the **same directory** as their corresponding source HTML files, preserving modern CSS layouts, web fonts, Base64 images, and local relative assets.

---

## 2. Tech Stack & Dependencies
* **Language:** Python 3.10+
* **GUI & Rendering Engine:** `PySide6` (specifically `QtWidgets`, `QtGui`, `QtCore`, and `QtWebEngineWidgets` / `QtWebEngineCore`)
  * *Why `QtWebEngine`:* Uses Chromium under the hood for accurate CSS Flexbox/Grid, SVG, and Base64 image rendering without requiring external binaries (`wkhtmltopdf`) or Windows GTK dependencies (`WeasyPrint`).
* **Packaging (Documentation only):** `PyInstaller`

---

## 3. Project Structure
Create the following modular structure, separating the PDF conversion queue from the main UI layout:

```text
html2pdf-desktop/
├── main.py              # Entry point; initializes QApplication and MainWindow
├── ui.py                # MainWindow, DropZone widget, PDF Options Bar, Activity Log
├── converter.py         # Async QWebEnginePage-based batch PDF conversion manager
├── test_converter.py    # Automated smoke test with sample HTML (CSS Grid, Base64 img)
├── requirements.txt     # Clean dependency list (PySide6)
└── README.md            # Setup, usage, and PyInstaller build instructions

```

---

## 4. Core Functional Requirements

### A. Input & File Discovery

* **Drag-and-Drop:** Accept single `.html`/`.htm` files, multiple files at once, or folders (recursively find all `.html`/`.htm` files inside dropped folders).
* **Fallback Picker:** Include a "Browse Files..." button for users who prefer a file dialog.
* Ignore unsupported file types gracefully and log them as skipped.

### B. Same-Directory Output & Collision Handling

* Save the output file to the exact same directory as the source file: `input_path.with_suffix(".pdf")`.
* **Collision Rule:**
* If "Overwrite existing `.pdf` files" is **checked**, overwrite the existing file.
* If **unchecked** (default), auto-increment the filename (`report_1.pdf`, `report_2.pdf`, etc.) so existing work is never overwritten.



### C. Rendering & Conversion Pipeline (`converter.py`)

* **Local Asset Resolution:** Load each file using `QUrl.fromLocalFile(str(input_path.resolve()))` so relative CSS stylesheets, local images, and fonts resolve automatically.
* **Layout Configuration (`QPageLayout`):**
* **Page Size:** Dropdown supporting `A4` (default), `Letter`, and `Legal`.
* **Orientation:** Dropdown supporting `Portrait` (default) and `Landscape`.
* **Margins:** Dropdown supporting `Default (10mm)`, `Narrow (5mm)`, and `None (0mm)`.


* **Background Graphics:** Enable/disable CSS background colors and images via `QWebEngineSettings.WebAttribute.PrintElementBackgrounds` (Default: ON).
* **Render Readiness:** Wait for the `loadFinished(bool)` signal before calling `page.printToPdf(output_path, page_layout)`. Include a short configurable settle delay (e.g., `QTimer.singleShot(250, ...)`) after `loadFinished` so embedded Base64 images and web fonts finish painting.

---

## 5. UI/UX & Async Architecture Requirements (`ui.py` & `converter.py`)

* **Important Qt Constraint:** `QWebEnginePage` **must** run on the main GUI thread (do NOT move it to a `QThread`). Instead, implement a **non-blocking, signal-driven queue** in `converter.py`:
1. Pop the next file from the queue.
2. Call `page.load(url)`.
3. On `loadFinished` → trigger `page.printToPdf(...)`.
4. On `pdfPrintingFinished(file_path, success)` → emit progress/log signals and immediately process the next file in the queue.


* **Drop Zone:** Large, visually distinct central area with hover/drag-enter visual feedback (`dragEnterEvent`, `dragLeaveEvent`, `dropEvent`).
* **Options Bar:**
* Dropdowns: **Page Size** (`A4`, `Letter`, `Legal`), **Orientation** (`Portrait`, `Landscape`), **Margins** (`Default`, `Narrow`, `None`).
* Checkboxes:
* `[x]` Print background colors & images (Default: ON)
* `[ ]` Overwrite existing `.pdf` files (Default: OFF)




* **Activity Log & Progress:**
* A read-only log area showing per-file status (`[OK]`, `[SKIP]`, `[ERR]`) and the resulting output path.
* A progress bar (`QProgressBar`) for batch conversions, a "Cancel" button to abort an active queue, and a "Clear Log" button.



---

## 6. Deliverables & Verification

1. Write clean, well-typed (Python type hints), production-ready code for all files in the project structure.
2. Include `test_converter.py` that boots a headless `QApplication`, creates a temporary HTML file containing CSS styling, a table, and a Base64-encoded 1x1 PNG, runs `converter.py`, and asserts that the `.pdf` file is created in the same directory and is non-empty (starts with `%PDF`).
3. Include a `README.md` with setup instructions (`pip install -r requirements.txt`) and the `PyInstaller` command (`pyinstaller --windowed --onedir --name HTML2PDF main.py`) — noting that `--onedir` is recommended over `--onefile` for `QtWebEngine` apps for faster startup.
