import os
import sys

os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication

from ui import MainWindow


if __name__ == "__main__":
    QApplication.setApplicationName("HTML2PDF")
    QApplication.setOrganizationName("HTML2PDF")
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
