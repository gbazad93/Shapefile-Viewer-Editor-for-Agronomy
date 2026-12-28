"""Save and export must keep table edits aligned with each row's geometry."""

import geopandas as gpd
import pandas as pd
from PySide6.QtWidgets import QFileDialog, QMessageBox

from layers import squares
from main import MainWindow
from qt_helpers import click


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


def _choose_save_path(monkeypatch, path):
    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(path), "selected"),
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: None)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args, **kwargs: None)
    monkeypatch.setattr(QMessageBox, "critical", lambda *args, **kwargs: None)


def _bounds_by_yield(gdf):
    paired = {}
    for _, row in gdf.iterrows():
        paired[float(row["yield_bu"])] = tuple(row.geometry.bounds)
    return paired


def _delete_first_row(qtbot, window):
    window.tableWidget.setCurrentCell(0, 0)
    click(qtbot, window, "Delete Selected Row")


def test_delete_first_row_save_keeps_remaining_attributes_with_their_geometries(
    qtbot, monkeypatch, tmp_path
):
    window = _load(qtbot, tmp_path)
    original_bounds = {
        10.0: (0.0, 0.0, 10.0, 10.0),
        20.0: (10.0, 0.0, 20.0, 10.0),
        30.0: (0.0, 10.0, 10.0, 20.0),
    }
    _delete_first_row(qtbot, window)

    save_path = tmp_path / "saved.shp"
    _choose_save_path(monkeypatch, save_path)
    window.save_shapefile()

    saved = gpd.read_file(save_path)
    assert len(saved) == 2
    assert set(saved["zone"]) == {"A", "B"}
    assert _bounds_by_yield(saved) == {
        20.0: original_bounds[20.0],
        30.0: original_bounds[30.0],
    }
    remaining = saved.loc[saved["yield_bu"] == 20.0, "geometry"].iloc[0]
    assert remaining.equals(squares().geometry.iloc[1])


def test_edit_cell_export_csv_and_geojson_include_the_new_value(
    qtbot, monkeypatch, tmp_path
):
    window = _load(qtbot, tmp_path)
    yield_column = window.attr_columns.index("yield_bu")
    window.tableWidget.item(0, yield_column).setText("999")

    csv_path = tmp_path / "attributes.csv"
    _choose_save_path(monkeypatch, csv_path)
    window.export_csv_attributes()
    exported = pd.read_csv(csv_path)
    assert "geometry" not in exported.columns
    assert 999.0 in set(exported["yield_bu"].astype(float))
    assert 10.0 not in set(exported["yield_bu"].astype(float))

    geojson_path = tmp_path / "layer.geojson"
    _choose_save_path(monkeypatch, geojson_path)
    window.export_geojson()
    geojson = gpd.read_file(geojson_path)
    edited = geojson.loc[geojson["yield_bu"].astype(float) == 999.0]
    assert len(edited) == 1
    assert tuple(edited.geometry.iloc[0].bounds) == (0.0, 0.0, 10.0, 10.0)


def test_delete_row_export_drops_that_feature_and_keeps_geometry_pairings(
    qtbot, monkeypatch, tmp_path
):
    window = _load(qtbot, tmp_path)
    _delete_first_row(qtbot, window)

    csv_path = tmp_path / "after_delete.csv"
    _choose_save_path(monkeypatch, csv_path)
    window.export_csv_attributes()
    exported = pd.read_csv(csv_path)
    assert sorted(exported["yield_bu"].astype(float)) == [20.0, 30.0]
    assert 10.0 not in set(exported["yield_bu"].astype(float))

    gpkg_path = tmp_path / "after_delete.gpkg"
    _choose_save_path(monkeypatch, gpkg_path)
    window.export_geopackage()
    saved = gpd.read_file(gpkg_path)
    assert len(saved) == 2
    assert _bounds_by_yield(saved) == {
        20.0: (10.0, 0.0, 20.0, 10.0),
        30.0: (0.0, 10.0, 10.0, 20.0),
    }
    assert 10.0 not in set(saved["yield_bu"].astype(float))


def test_add_row_save_keeps_null_geometry_on_the_new_feature(
    qtbot, monkeypatch, tmp_path
):
    window = _load(qtbot, tmp_path)
    click(qtbot, window, "Add Row")

    save_path = tmp_path / "with_new_row.shp"
    _choose_save_path(monkeypatch, save_path)
    window.save_shapefile()

    saved = gpd.read_file(save_path)
    assert len(saved) == 4
    original = squares()
    for yield_bu, geometry in zip(original["yield_bu"], original.geometry):
        match = saved.loc[saved["yield_bu"].astype(float) == float(yield_bu)]
        assert len(match) == 1
        assert match.geometry.iloc[0].equals(geometry)
    new_feature = saved.loc[saved["yield_bu"].isna()]
    assert len(new_feature) == 1
    new_geometry = new_feature.geometry.iloc[0]
    assert new_geometry is None or new_geometry.is_empty


def test_failed_save_does_not_replace_the_in_memory_layer(
    qtbot, monkeypatch, tmp_path
):
    window = _load(qtbot, tmp_path)
    yield_column = window.attr_columns.index("yield_bu")
    window.tableWidget.item(0, yield_column).setText("999")
    original_yields = list(window.gdf["yield_bu"])

    def _fail_to_file(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(gpd.GeoDataFrame, "to_file", _fail_to_file)
    _choose_save_path(monkeypatch, tmp_path / "failed.shp")
    window.save_shapefile()

    assert list(window.gdf["yield_bu"]) == original_yields
    assert 999.0 not in set(window.gdf["yield_bu"].astype(float))
