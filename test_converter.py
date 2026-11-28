from __future__ import annotations

import base64
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from converter import BatchConverter, ConversionOptions


PNG_1X1 = base64.b64encode(
    bytes.fromhex(
        "89504e470d0a1a0a0000000d4948445200000001000000010806"
        "0000001f15c4890000000d49444154789c63f8cffc3f00050001"
        "0501b68bc30000000049454e44ae426082"
    )
).decode("ascii")


def run_smoke_test() -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    with tempfile.TemporaryDirectory() as temp_dir:
        source = Path(temp_dir) / "sample.html"
        source.write_text(
            """
            <!doctype html>
            <html>
              <head>
                <meta charset="utf-8">
                <style>
                  body { font-family: sans-serif; margin: 20px; background: #eef2ff; }
                  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
                  table { width: 100%; border-collapse: collapse; }
                  th, td { border: 1px solid #334155; padding: 8px; }
                </style>
              </head>
              <body>
                <h1>PDF smoke test</h1>
                <div class="grid"><div>CSS Grid</div><div><img src="data:image/png;base64,__PNG_DATA__"></div></div>
                <table><tr><th>Name</th><th>Status</th></tr><tr><td>Test</td><td>OK</td></tr></table>
              </body>
            </html>
            """.replace("__PNG_DATA__", PNG_1X1),
            encoding="utf-8",
        )

        converter = BatchConverter()
        completed = False
        success = False
        output_path: Path | None = None

        def on_success(_source: str, output: str) -> None:
            nonlocal success, output_path
            success = True
            output_path = Path(output)

        def on_finished() -> None:
            nonlocal completed
            completed = True

        converter.file_succeeded.connect(on_success)
        converter.finished.connect(on_finished)
        converter.start(
            [source],
            ConversionOptions(settle_delay_ms=250, overwrite=True),
        )

        timeout = QTimer()
        timeout.setSingleShot(True)
        timeout.timeout.connect(app.quit)
        timeout.start(15000)
        while not completed and timeout.isActive():
            app.processEvents()
            QTimer.singleShot(1, lambda: None)

        app.processEvents()
        assert completed, "PDF conversion timed out"
        assert success, "PDF conversion did not report success"
        assert output_path is not None
        assert output_path.parent == source.parent
        assert output_path.name == "sample.pdf"
        assert output_path.stat().st_size > 0
        assert output_path.read_bytes().startswith(b"%PDF")
        print(f"PASS: {output_path}")


if __name__ == "__main__":
    run_smoke_test()
