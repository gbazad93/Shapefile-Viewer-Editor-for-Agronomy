"""Attribute-table load, filter, row edits, and mass update."""

import geopandas as gpd
from PySide6.QtWidgets import QDialog
from shapely.geometry import box

from main import MainWindow, MassUpdateDialog
from qt_helpers import click


def _plots():
    return gpd.GeoDataFrame(
        {"field": ["north", "south"], "yield_bu": [10.0, 25.0]},
        geometry=[box(0, 0, 10, 10), box(10, 0, 20, 10)],
        crs="EPSG:32615",
    )


def _write_shapefile(tmp_path):
    path = tmp_path / "plots.shp"
    _plots().to_file(path)
    return path


def _column_values(window, name):
    column = window.attr_columns.index(name)
    values = []
    for row in range(window.tableWidget.rowCount()):
        item = window.tableWidget.item(row, column)
        values.append("" if item is None else item.text())
    return values


def _load(qtbot, tmp_path):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.load_shapefile(str(_write_shapefile(tmp_path)))
    return window


def test_main_window_starts_with_no_layer(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    assert window.windowTitle().startswith("Shapefile Editor")
    assert window.gdf is None
    assert window.tableWidget.rowCount() == 0
    assert "No shapefile loaded" in window.statusBar().currentMessage()


def test_load_shapefile_fills_the_attribute_table(qtbot, tmp_path):
    window = _load(qtbot, tmp_path)

    assert len(window.gdf) == 2
    assert window.attr_columns == ["field", "yield_bu"]
    assert window.tableWidget.rowCount() == 2
    assert window.tableWidget.columnCount() == 2
    assert sorted(_column_values(window, "field")) == ["north", "south"]
    assert sorted(float(value) for value in _column_values(window, "yield_bu")) == [10.0, 25.0]
    assert "Loaded:" in window.statusBar().currentMessage()


def test_load_missing_shapefile_reports_an_error(qtbot, monkeypatch, tmp_path):
    errors = []
    monkeypatch.setattr(
        "main.QMessageBox.critical",
        lambda *args, **kwargs: errors.append(args),
    )
    window = MainWindow()
    qtbot.addWidget(window)
    window.load_shapefile(str(tmp_path / "missing.shp"))

    assert window.gdf is None
    assert errors
    assert errors[0][1] == "Error"
    assert "Failed to open Shapefile" in errors[0][2]


def test_filter_is_case_insensitive_and_clear_shows_every_row(qtbot, tmp_path):
    window = _load(qtbot, tmp_path)
    window.filterColumnCombo.setCurrentText("field")
    qtbot.keyClicks(window.filterLineEdit, "NORTH")
    click(qtbot, window, "Apply Filter")

    hidden = {
        _column_values(window, "field")[row]: window.tableWidget.isRowHidden(row)
        for row in range(window.tableWidget.rowCount())
    }
    assert hidden == {"north": False, "south": True}

    click(qtbot, window, "Clear Filter")
    assert window.filterLineEdit.text() == ""
    assert not any(
        window.tableWidget.isRowHidden(row) for row in range(window.tableWidget.rowCount())
    )


def test_filter_without_a_column_warns(qtbot, monkeypatch):
    warnings = []
    monkeypatch.setattr(
        "main.QMessageBox.warning",
        lambda *args, **kwargs: warnings.append(args),
    )
    window = MainWindow()
    qtbot.addWidget(window)
    click(qtbot, window, "Apply Filter")

    assert warnings
    assert warnings[0][1] == "Filter Error"


def test_add_row_and_delete_selected_row(qtbot, tmp_path):
    window = _load(qtbot, tmp_path)
    click(qtbot, window, "Add Row")
    assert window.tableWidget.rowCount() == 3

    window.tableWidget.setCurrentCell(window.tableWidget.rowCount() - 1, 0)
    click(qtbot, window, "Delete Selected Row")
    assert window.tableWidget.rowCount() == 2


def test_delete_selected_column_updates_the_filter_list(qtbot, tmp_path):
    window = _load(qtbot, tmp_path)
    field_column = window.attr_columns.index("field")
    window.tableWidget.setCurrentCell(0, field_column)
    click(qtbot, window, "Delete Selected Column")

    assert window.attr_columns == ["yield_bu"]
    assert window.tableWidget.columnCount() == 1
    assert window.filterColumnCombo.currentText() == "yield_bu"


def test_delete_with_nothing_selected_warns_and_keeps_the_table(qtbot, monkeypatch, tmp_path):
    warnings = []
    monkeypatch.setattr(
        "main.QMessageBox.warning",
        lambda *args, **kwargs: warnings.append(args),
    )
    window = _load(qtbot, tmp_path)
    click(qtbot, window, "Delete Selected Row")
    click(qtbot, window, "Delete Selected Column")

    assert window.tableWidget.rowCount() == 2
    assert window.tableWidget.columnCount() == 2
    assert [call[1] for call in warnings] == ["Delete Row", "Delete Column"]


def _accept_mass_update(operation_attr, value):
    def _exec(self):
        for checkbox in self.checkboxes:
            checkbox.setChecked(checkbox.text() == "yield_bu")
        getattr(self, operation_attr).setChecked(True)
        self.value_edit.setText(value)
        MassUpdateDialog.accept(self)
        return QDialog.DialogCode.Accepted

    return _exec


def test_mass_update_adds_to_the_selected_numeric_column(qtbot, monkeypatch, tmp_path):
    notes = []
    monkeypatch.setattr(
        "main.QMessageBox.information",
        lambda *args, **kwargs: notes.append(args),
    )
    monkeypatch.setattr(MassUpdateDialog, "exec", _accept_mass_update("radio_add", "5"))
    window = _load(qtbot, tmp_path)
    fields_before = _column_values(window, "field")
    click(qtbot, window, "Mass Update")

    assert sorted(float(value) for value in _column_values(window, "yield_bu")) == [15.0, 30.0]
    assert _column_values(window, "field") == fields_before
    assert notes and notes[0][1] == "Success"


def test_mass_update_divide_by_zero_leaves_values_unchanged(qtbot, monkeypatch, tmp_path):
    warnings = []
    monkeypatch.setattr(
        "main.QMessageBox.warning",
        lambda *args, **kwargs: warnings.append(args),
    )
    monkeypatch.setattr(
        "main.QMessageBox.information",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(MassUpdateDialog, "exec", _accept_mass_update("radio_div", "0"))
    window = _load(qtbot, tmp_path)
    click(qtbot, window, "Mass Update")

    assert sorted(float(value) for value in _column_values(window, "yield_bu")) == [10.0, 25.0]
    assert warnings
    assert warnings[0][1] == "Error"
    assert "divide by zero" in warnings[0][2]


def test_mass_update_dialog_reads_the_form(qtbot):
    dlg = MassUpdateDialog(["yield_bu", "field"])
    qtbot.addWidget(dlg)
    dlg.checkboxes[0].setChecked(True)
    dlg.radio_mul.setChecked(True)
    dlg.value_edit.setText("1.5")
    click(qtbot, dlg, "OK")

    assert dlg.result() == QDialog.DialogCode.Accepted
    assert dlg.getSelectedColumns() == ["yield_bu"]
    assert dlg.getOperation() == "multiply"
    assert dlg.getValue() == 1.5


def test_mass_update_dialog_rejects_a_non_numeric_value(qtbot, monkeypatch):
    warnings = []
    monkeypatch.setattr(
        "main.QMessageBox.warning",
        lambda *args, **kwargs: warnings.append(args),
    )
    dlg = MassUpdateDialog(["yield_bu"])
    qtbot.addWidget(dlg)
    dlg.value_edit.setText("nope")
    dlg.accept()

    assert dlg.result() != QDialog.DialogCode.Accepted
    assert dlg.getValue() == 0
    assert warnings and warnings[0][1] == "Invalid Value"
