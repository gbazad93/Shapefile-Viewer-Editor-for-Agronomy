"""Map, statistics, and spatial tools must use unsaved attribute-table edits."""

from PySide6.QtWidgets import QDialog

from layers import squares
from main import MainWindow
from qt_helpers import click
from spatial_tools import SpatialToolsDialog


def _write_squares(tmp_path):
    path = tmp_path / "squares.shp"
    squares().to_file(path)
    return path


def _load(qtbot, tmp_path):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.load_shapefile(str(_write_squares(tmp_path)))
    return window


def _row_with_yield(window, value):
    column = window.attr_columns.index("yield_bu")
    for row in range(window.tableWidget.rowCount()):
        item = window.tableWidget.item(row, column)
        if item is not None and float(item.text()) == value:
            return row
    raise AssertionError(f"No table row with yield_bu={value}")


def _edit_yield(window, old_value, new_value):
    column = window.attr_columns.index("yield_bu")
    row = _row_with_yield(window, old_value)
    window.tableWidget.item(row, column).setText(str(new_value))


def _yields(gdf):
    return [float(value) for value in gdf["yield_bu"]]


def _bounds_by_yield(gdf):
    paired = {}
    for _, row in gdf.iterrows():
        paired[float(row["yield_bu"])] = tuple(row.geometry.bounds)
    return paired


class _CaptureDialog:
    """Stand-in that records the layer a dialog was opened with."""

    received = None

    def __init__(self, gdf, parent=None):
        type(self).received = gdf

    def exec(self):
        return QDialog.DialogCode.Rejected


def test_view_map_and_statistics_receive_unsaved_cell_edits(
    qtbot, monkeypatch, tmp_path
):
    window = _load(qtbot, tmp_path)
    _edit_yield(window, 10.0, 999)

    class MapCapture(_CaptureDialog):
        received = None

    class StatsCapture(_CaptureDialog):
        received = None

    monkeypatch.setattr("main.MapDialog", MapCapture)
    monkeypatch.setattr("main.StatisticsDialog", StatsCapture)

    window.view_map()
    window.show_statistics()

    assert _yields(MapCapture.received) == [999.0, 20.0, 30.0]
    assert _yields(StatsCapture.received) == [999.0, 20.0, 30.0]
    assert list(window.gdf["yield_bu"]) == [10.0, 20.0, 30.0]


def test_view_map_after_row_delete_keeps_remaining_features_and_geometries(
    qtbot, monkeypatch, tmp_path
):
    window = _load(qtbot, tmp_path)
    last_row = window.tableWidget.rowCount() - 1
    window.tableWidget.setCurrentCell(last_row, 0)
    click(qtbot, window, "Delete Selected Row")
    assert window.tableWidget.rowCount() == 2

    class MapCapture(_CaptureDialog):
        received = None

    monkeypatch.setattr("main.MapDialog", MapCapture)
    window.view_map()

    received = MapCapture.received
    assert len(received) == 2
    assert _yields(received) == [10.0, 20.0]
    assert _bounds_by_yield(received) == {
        10.0: (0.0, 0.0, 10.0, 10.0),
        20.0: (10.0, 0.0, 20.0, 10.0),
    }
    remaining = received.loc[received["yield_bu"] == 20.0, "geometry"].iloc[0]
    assert remaining.equals(squares().geometry.iloc[1])


def test_spatial_tools_keep_unsaved_edits_when_a_result_adds_a_column(
    qtbot, monkeypatch, tmp_path
):
    window = _load(qtbot, tmp_path)
    _edit_yield(window, 10.0, 999)
    received = {}

    def _accept_area(self):
        qtbot.addWidget(self)
        received["yields"] = _yields(self.gdf)
        self.operation_combo.setCurrentText("Calculate Area")
        self.area_field.setText("area_m2")
        self._run_tool()
        return self.result()

    monkeypatch.setattr(SpatialToolsDialog, "exec", _accept_area)
    window.open_spatial_tools()

    assert received["yields"] == [999.0, 20.0, 30.0]
    assert "area_m2" in window.attr_columns
    yield_column = window.attr_columns.index("yield_bu")
    table_yields = [
        float(window.tableWidget.item(row, yield_column).text())
        for row in range(window.tableWidget.rowCount())
    ]
    assert table_yields == [999.0, 20.0, 30.0]
    assert list(window.gdf["yield_bu"]) == [999.0, 20.0, 30.0]
