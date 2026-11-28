from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QDragEnterEvent, QDragLeaveEvent, QDropEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from converter import BatchConverter, ConversionOptions


class DropZone(QFrame):
    def __init__(self, parent: "MainWindow") -> None:
        super().__init__(parent)
        self.owner = parent
        self.setAcceptDrops(True)
        self.setMinimumHeight(180)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet(
            "DropZone { border: 2px dashed #8a98a8; border-radius: 12px; "
            "background: #f7f9fb; }"
            "DropZone:hover { border-color: #3b82f6; background: #eef6ff; }"
        )

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("Drag & drop HTML files or folders")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 18px; font-weight: 600;")
        subtitle = QLabel(".html and .htm")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        browse = QPushButton("Browse Files...")
        browse.setFixedWidth(160)
        browse.clicked.connect(parent.browse_files)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(12)
        layout.addWidget(browse, alignment=Qt.AlignmentFlag.AlignCenter)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setStyleSheet(
                "DropZone { border: 2px solid #2563eb; border-radius: 12px; "
                "background: #dbeafe; }"
            )

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        del event
        self._reset_style()

    def dropEvent(self, event: QDropEvent) -> None:
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        self._reset_style()
        if paths:
            self.owner.enqueue(paths)
        event.acceptProposedAction()

    def _reset_style(self) -> None:
        self.setStyleSheet(
            "DropZone { border: 2px dashed #8a98a8; border-radius: 12px; "
            "background: #f7f9fb; }"
            "DropZone:hover { border-color: #3b82f6; background: #eef6ff; }"
        )


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("HTML2PDF")
        self.resize(760, 620)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(16, 16, 16, 16)

        self.drop_zone = DropZone(self)
        main_layout.addWidget(self.drop_zone)

        options = QFrame()
        options_layout = QHBoxLayout(options)
        options_layout.setContentsMargins(8, 8, 8, 8)

        options_layout.addWidget(QLabel("Page"))
        self.page_size = QComboBox()
        self.page_size.addItems(["A4", "Letter", "Legal"])
        options_layout.addWidget(self.page_size)

        options_layout.addWidget(QLabel("Orientation"))
        self.orientation = QComboBox()
        self.orientation.addItems(["Portrait", "Landscape"])
        options_layout.addWidget(self.orientation)

        options_layout.addWidget(QLabel("Margins"))
        self.margins = QComboBox()
        self.margins.addItems(["Default", "Narrow", "None"])
        options_layout.addWidget(self.margins)

        self.print_backgrounds = QCheckBox("Print backgrounds")
        self.print_backgrounds.setChecked(True)
        options_layout.addWidget(self.print_backgrounds)

        self.overwrite = QCheckBox("Overwrite existing PDFs")
        options_layout.addWidget(self.overwrite)
        options_layout.addStretch()
        main_layout.addWidget(options)

        log_header = QHBoxLayout()
        log_header.addWidget(QLabel("Activity"))
        log_header.addStretch()
        self.clear_button = QPushButton("Clear Log")
        self.clear_button.clicked.connect(self.clear_log)
        log_header.addWidget(self.clear_button)
        main_layout.addLayout(log_header)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        main_layout.addWidget(self.log, 1)

        controls = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        controls.addWidget(self.progress, 1)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel)
        controls.addWidget(self.cancel_button)
        main_layout.addLayout(controls)

        self.converter = BatchConverter(self)
        self.converter.started.connect(self._on_started)
        self.converter.progress.connect(self._on_progress)
        self.converter.file_succeeded.connect(self._on_success)
        self.converter.file_failed.connect(self._on_failure)
        self.converter.file_skipped.connect(self._on_skipped)
        self.converter.finished.connect(self._on_finished)
        self.converter.cancelled.connect(self._on_cancelled)

    def browse_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select HTML Files",
            str(Path.home()),
            "HTML Files (*.html *.htm);;All Files (*)",
        )
        if files:
            self.enqueue(files)

    def enqueue(self, paths: list[str]) -> None:
        if self.converter.is_running:
            self.log_append("[SKIP] A conversion batch is already in progress")
            return

        options = ConversionOptions(
            page_size=self.page_size.currentText(),
            orientation=self.orientation.currentText(),
            margins=self.margins.currentText(),
            print_backgrounds=self.print_backgrounds.isChecked(),
            overwrite=self.overwrite.isChecked(),
        )
        self.converter.start(paths, options)

    def cancel(self) -> None:
        self.converter.cancel()

    def clear_log(self) -> None:
        self.log.clear()

    def log_append(self, message: str) -> None:
        self.log.append(message)

    def _on_started(self, count: int) -> None:
        self.progress.setRange(0, count)
        self.progress.setValue(0)
        self.cancel_button.setEnabled(count > 0)
        if count:
            self.log_append(f"Starting {count} conversion(s)")

    def _on_progress(self, completed: int, total: int) -> None:
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(completed)

    def _on_success(self, source: str, output: str) -> None:
        self.log_append(f"[OK] {source} -> {output}")

    def _on_failure(self, source: str, error: str) -> None:
        self.log_append(f"[ERR] {source}: {error}")

    def _on_skipped(self, path: str) -> None:
        self.log_append(f"[SKIP] Unsupported or missing path: {path}")

    def _on_cancelled(self) -> None:
        self.log_append("[SKIP] Conversion cancelled")

    def _on_finished(self) -> None:
        self.cancel_button.setEnabled(False)
