"""Statistics text, the About dialog, and layout scale-bar rounding."""

import geopandas as gpd
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QTableWidget
from shapely.geometry import box

from about_dialog import AboutDialog
from layers import squares
from layout_designer import MapLayoutDialog
from main import MainWindow
from qt_helpers import click
from statistics_viewer import StatisticsDialog


def _label_texts(widget):
    return [label.text() for label in widget.findChildren(QLabel)]


def test_statistics_for_a_projected_layer_report_counts_bounds_and_area(qtbot):
    gdf = squares()
    dlg = StatisticsDialog(gdf)
    qtbot.addWidget(dlg)

    assert dlg.windowTitle().startswith("Shapefile Statistics")
    assert [dlg.tabs.tabText(index) for index in range(dlg.tabs.count())] == [
        "General Info",
        "Spatial Info",
        "Attributes",
        "Charts",
    ]
    texts = _label_texts(dlg)
    assert "3" in texts
    assert "2" in texts
    assert "Polygon" in texts
    assert "EPSG:32615" in texts
    assert "32615" in texts
    assert "0.000000" in texts
    assert "20.000000" in texts
    assert "300.00 square units" in texts
    assert "100.00 square units" in texts

    table = dlg.findChild(QTableWidget)
    rows = {
        table.item(row, 0).text(): row for row in range(table.rowCount())
    }
    zone_row = rows["zone"]
    yield_row = rows["yield_bu"]
    assert table.item(zone_row, 1).text() == str(gdf["zone"].dtype)
    assert table.item(zone_row, 2).text() == "2"
    assert table.item(zone_row, 3).text() == "N/A"
    assert table.item(zone_row, 4).text() == "N/A"
    assert table.item(yield_row, 2).text() == "3"
    assert table.item(yield_row, 3).text() == "10.00"
    assert table.item(yield_row, 4).text() == "30.00"


def test_statistics_skip_area_figures_on_a_geographic_crs(qtbot):
    gdf = gpd.GeoDataFrame(
        {"name": ["plot"]},
        geometry=[box(-93.6, 41.6, -93.5, 41.7)],
        crs="EPSG:4326",
    )
    dlg = StatisticsDialog(gdf)
    qtbot.addWidget(dlg)
    texts = _label_texts(dlg)

    assert "EPSG:4326" in texts
    assert "Note: Area calculations require a projected coordinate system." in texts
    assert not any("square units" in text for text in texts)


def test_statistics_for_a_layer_without_a_crs(qtbot):
    gdf = gpd.GeoDataFrame({"name": ["plot"]}, geometry=[box(0, 0, 1, 1)])
    dlg = StatisticsDialog(gdf)
    qtbot.addWidget(dlg)
    texts = _label_texts(dlg)

    assert "None" in texts
    assert "N/A" in texts
    assert "Note: Area calculations require a projected coordinate system." in texts


def test_show_statistics_opens_after_add_row_with_missing_geometry(
    qtbot, monkeypatch, tmp_path
):
    path = tmp_path / "squares.shp"
    squares().to_file(path)
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.load_shapefile(str(path))
    click(qtbot, window, "Add Row")

    opened = []
    errors = []

    def _exec(self):
        opened.append(self)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(StatisticsDialog, "exec", _exec)
    monkeypatch.setattr(
        "main.QMessageBox.critical",
        lambda *args, **kwargs: errors.append(args),
    )

    window.show_statistics()

    assert errors == []
    assert len(opened) == 1
    dlg = opened[0]
    assert [dlg.tabs.tabText(index) for index in range(dlg.tabs.count())] == [
        "General Info",
        "Spatial Info",
        "Attributes",
        "Charts",
    ]
    texts = _label_texts(dlg)
    assert "Polygon, Missing" in texts
    assert "4" in texts


def test_about_dialog_shows_version_and_closes(qtbot):
    dlg = AboutDialog()
    qtbot.addWidget(dlg)
    texts = _label_texts(dlg)

    assert dlg.windowTitle() == "About Shapefile Editor"
    assert "Version 1.1" in texts
    assert "Bobby Azad" in texts
    close = next(button for button in dlg.findChildren(QPushButton) if button.text() == "Close")
    assert close is not None
    click(qtbot, dlg, "Close")
    assert dlg.result() == QDialog.DialogCode.Accepted


def test_layout_scale_length_rounds_to_1_2_5_steps(qtbot):
    dlg = MapLayoutDialog(squares())
    qtbot.addWidget(dlg)

    assert dlg.windowTitle() == "Map Layout Designer"
    assert dlg.unit_label == "m"
    assert dlg.fig.axes
    assert [dlg._nice_scale_length(raw) for raw in (0, -5, 100, 199, 250, 640, 23)] == [
        1,
        1,
        100,
        100,
        200,
        500,
        20,
    ]
