"""Headless Qt setup.

QT_QPA_PLATFORM must be set before PySide6 creates a QApplication. pytest-qt
selects PySide6 from pytest.ini (qt_api) and from PYTEST_QT_API.
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PYTEST_QT_API", "pyside6")
