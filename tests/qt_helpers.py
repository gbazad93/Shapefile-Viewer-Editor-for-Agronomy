"""Small helpers for driving widgets without a display."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton


def click(qtbot, parent, label):
    parent.show()
    matches = [button for button in parent.findChildren(QPushButton) if button.text() == label]
    assert matches, f"No button labeled {label!r}"
    qtbot.mouseClick(matches[0], Qt.MouseButton.LeftButton)
