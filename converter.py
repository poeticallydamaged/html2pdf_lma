from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from PySide6.QtCore import QMarginsF, QObject, QTimer, Signal, Slot
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PySide6.QtCore import QUrl


SUPPORTED_EXTENSIONS = {".html", ".htm"}


@dataclass(frozen=True)
class ConversionOptions:
    page_size: str = "A4"
    orientation: str = "Portrait"
    margins: str = "Default"
    print_backgrounds: bool = True
    overwrite: bool = False
    settle_delay_ms: int = 250


def discover_html_files(paths: Iterable[str | Path]) -> tuple[list[Path], list[Path]]:
    """Return supported HTML files and unsupported paths for reporting."""
    files: list[Path] = []
    skipped: list[Path] = []
    seen: set[Path] = set()

    for raw_path in paths:
        path = Path(raw_path).expanduser()
        if path.is_dir():
            candidates = sorted(
                (child for child in path.rglob("*") if child.is_file()),
                key=lambda item: str(item).lower(),
            )
            for candidate in candidates:
                if candidate.suffix.lower() in SUPPORTED_EXTENSIONS:
                    resolved = candidate.resolve()
                    if resolved not in seen:
                        seen.add(resolved)
                        files.append(resolved)
                else:
                    skipped.append(candidate)
        elif path.is_file():
            resolved = path.resolve()
            if path.suffix.lower() in SUPPORTED_EXTENSIONS:
                if resolved not in seen:
                    seen.add(resolved)
                    files.append(resolved)
            else:
                skipped.append(resolved)
        else:
            skipped.append(path)

    return files, skipped


def unique_output_path(source: Path, overwrite: bool) -> Path:
    destination = source.with_suffix(".pdf")
    if overwrite or not destination.exists():
        return destination

    index = 1
    while True:
        candidate = source.with_name(f"{source.stem}_{index}.pdf")
        if not candidate.exists():
            return candidate
        index += 1


class BatchConverter(QObject):
    started = Signal(int)
    progress = Signal(int, int)
    file_succeeded = Signal(str, str)
    file_failed = Signal(str, str)
    file_skipped = Signal(str)
    finished = Signal()
    cancelled = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._queue: list[Path] = []
        self._total = 0
        self._completed = 0
        self._options = ConversionOptions()
        self._cancelled = False
        self._active_source: Path | None = None
        self._active_output: Path | None = None
        self._settle_timer = QTimer(self)
        self._settle_timer.setSingleShot(True)
        self._settle_timer.timeout.connect(self._print_current_page)

        self.page = QWebEnginePage(self)
        self.page.loadFinished.connect(self._on_load_finished)
        self.page.pdfPrintingFinished.connect(self._on_pdf_finished)

    def set_print_backgrounds(self, enabled: bool) -> None:
        self.page.settings().setAttribute(
            QWebEngineSettings.WebAttribute.PrintElementBackgrounds, enabled
        )

    def start(self, files: Iterable[str | Path], options: ConversionOptions | None = None) -> None:
        if self.is_running:
            return

        supported, skipped = discover_html_files(files)
        self._options = options or ConversionOptions()
        self.set_print_backgrounds(self._options.print_backgrounds)
        self._queue = supported
        self._total = len(supported)
        self._completed = 0
        self._cancelled = False

        for skipped_path in skipped:
            self.file_skipped.emit(str(skipped_path))

        self.started.emit(self._total)
        self.progress.emit(0, self._total)
        if self._total:
            QTimer.singleShot(0, self._start_next)
        else:
            self.finished.emit()

    @property
    def is_running(self) -> bool:
        return bool(self._queue) or self._active_source is not None

    def cancel(self) -> None:
        if not self.is_running:
            return
        self._cancelled = True
        self._settle_timer.stop()
        self._queue.clear()
        self._active_source = None
        self._active_output = None
        self.page.stop()
        self.cancelled.emit()
        self.finished.emit()

    @Slot()
    def _start_next(self) -> None:
        if self._cancelled:
            return
        if not self._queue:
            self._active_source = None
            self._active_output = None
            self.finished.emit()
            return

        source = self._queue.pop(0)
        self._active_source = source
        self._active_output = unique_output_path(source, self._options.overwrite)
        self.page.load(QUrl.fromLocalFile(str(source.resolve())))

    @Slot(bool)
    def _on_load_finished(self, success: bool) -> None:
        if self._cancelled or self._active_source is None:
            return
        if not success:
            source = str(self._active_source)
            self.file_failed.emit(source, "WebEngine failed to load the HTML file")
            self._complete_current_file(success=False)
            return

        self._settle_timer.start(max(0, self._options.settle_delay_ms))

    @Slot()
    def _print_current_page(self) -> None:
        if self._cancelled or self._active_output is None:
            return

        page_layout = self._make_page_layout()
        self.page.printToPdf(str(self._active_output.resolve()), page_layout)

    def _make_page_layout(self) -> QPageLayout:
        page_ids = {
            "A4": QPageSize.PageSizeId.A4,
            "Letter": QPageSize.PageSizeId.Letter,
            "Legal": QPageSize.PageSizeId.Legal,
        }
        orientation = (
            QPageLayout.Orientation.Landscape
            if self._options.orientation == "Landscape"
            else QPageLayout.Orientation.Portrait
        )
        margins_mm = {"Default": 10.0, "Narrow": 5.0, "None": 0.0}
        margin = margins_mm.get(self._options.margins, 10.0)
        page_size = QPageSize(page_ids.get(self._options.page_size, QPageSize.PageSizeId.A4))
        margins = QMarginsF(margin, margin, margin, margin)
        layout = QPageLayout(page_size, orientation, margins, QPageLayout.Unit.Millimeter)
        return layout

    @Slot(str, bool)
    def _on_pdf_finished(self, file_path: str, success: bool) -> None:
        if self._cancelled:
            return
        if success:
            output = Path(file_path)
            source = str(self._active_source) if self._active_source else ""
            self.file_succeeded.emit(source, str(output))
        else:
            source = str(self._active_source) if self._active_source else ""
            self.file_failed.emit(source, "Qt could not generate the PDF")

        self._complete_current_file(success=success)

    def _complete_current_file(self, success: bool) -> None:
        del success
        self._completed += 1
        self.progress.emit(self._completed, self._total)
        self._active_source = None
        self._active_output = None
        QTimer.singleShot(0, self._start_next)
