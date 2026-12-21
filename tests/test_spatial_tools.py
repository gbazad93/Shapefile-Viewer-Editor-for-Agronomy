"""Spatial tool calculations on tiny projected layers."""

import geopandas as gpd
import pytest
from PySide6.QtWidgets import QDialog, QMessageBox
from shapely.geometry import box

from spatial_tools import SpatialToolsDialog

from layers import ditch, one_square, squares
from qt_helpers import click


def _run(qtbot, dlg):
    qtbot.addWidget(dlg)
    click(qtbot, dlg, "Run")
    return dlg


def test_buffer_uses_the_entered_distance_and_keeps_the_source(qtbot):
    gdf = one_square()
    source_area = gdf.geometry.area.iloc[0]
    dlg = SpatialToolsDialog(gdf)
    dlg.operation_combo.setCurrentText("Buffer")
    dlg.buffer_distance.setText("5")

    _run(qtbot, dlg)

    expected = gdf.geometry.buffer(5).area.iloc[0]
    assert dlg.result() == QDialog.DialogCode.Accepted
    assert dlg.result_gdf.geometry.area.iloc[0] == pytest.approx(expected)
    assert expected > source_area
    assert gdf.geometry.area.iloc[0] == source_area
    assert dlg.status_message == "Buffer applied (distance=5.0)."


def test_buffer_rejects_a_non_numeric_distance(qtbot, monkeypatch):
    warnings = []
    monkeypatch.setattr(
        "spatial_tools.QMessageBox.warning",
        lambda *args, **kwargs: warnings.append(args),
    )
    dlg = SpatialToolsDialog(one_square())
    dlg.operation_combo.setCurrentText("Buffer")
    dlg.buffer_distance.setText("five")

    _run(qtbot, dlg)

    assert dlg.result_gdf is None
    assert warnings
    assert warnings[0][1] == "Invalid Input"


@pytest.mark.filterwarnings("ignore:Geometry is in a geographic CRS:UserWarning")
def test_buffer_on_geographic_crs_stops_when_declined(qtbot, monkeypatch):
    monkeypatch.setattr(
        "spatial_tools.QMessageBox.warning",
        lambda *args, **kwargs: QMessageBox.StandardButton.No,
    )
    gdf = gpd.GeoDataFrame(
        {"name": ["plot"]},
        geometry=[box(0, 0, 1, 1)],
        crs="EPSG:4326",
    )
    dlg = SpatialToolsDialog(gdf)
    dlg.operation_combo.setCurrentText("Buffer")
    dlg.buffer_distance.setText("0.1")

    _run(qtbot, dlg)

    assert dlg.result_gdf is None
    assert gdf.geometry.area.iloc[0] == pytest.approx(1)


@pytest.mark.filterwarnings("ignore:Geometry is in a geographic CRS:UserWarning")
def test_buffer_on_geographic_crs_runs_when_confirmed(qtbot, monkeypatch):
    monkeypatch.setattr(
        "spatial_tools.QMessageBox.warning",
        lambda *args, **kwargs: QMessageBox.StandardButton.Yes,
    )
    gdf = gpd.GeoDataFrame(
        {"name": ["plot"]},
        geometry=[box(0, 0, 1, 1)],
        crs="EPSG:4326",
    )
    dlg = SpatialToolsDialog(gdf)
    dlg.operation_combo.setCurrentText("Buffer")
    dlg.buffer_distance.setText("0.1")

    _run(qtbot, dlg)

    assert dlg.result_gdf is not None
    assert dlg.result_gdf.geometry.area.iloc[0] > 1
    assert "Buffer applied" in dlg.status_message


def test_dissolve_by_field_merges_features_that_share_a_value(qtbot):
    gdf = squares()
    dlg = SpatialToolsDialog(gdf)
    dlg.operation_combo.setCurrentText("Dissolve")
    dlg.dissolve_field.setCurrentText("zone")

    _run(qtbot, dlg)

    result = dlg.result_gdf
    assert len(gdf) == 3
    assert len(result) == 2
    areas = dict(zip(result["zone"], result.geometry.area))
    assert areas["A"] == pytest.approx(200)
    assert areas["B"] == pytest.approx(100)
    assert dlg.status_message == "Dissolve completed."


def test_dissolve_all_makes_one_feature(qtbot):
    dlg = SpatialToolsDialog(squares())
    dlg.operation_combo.setCurrentText("Dissolve")
    dlg.dissolve_field.setCurrentText("<All>")

    _run(qtbot, dlg)

    assert len(dlg.result_gdf) == 1
    assert dlg.result_gdf.geometry.area.iloc[0] == pytest.approx(300)


def test_calculate_area_writes_planar_area_on_a_projected_crs(qtbot):
    dlg = SpatialToolsDialog(squares())
    dlg.operation_combo.setCurrentText("Calculate Area")
    dlg.area_field.setText("area_m2")

    _run(qtbot, dlg)

    assert list(dlg.result_gdf["area_m2"]) == pytest.approx([100, 100, 100])
    assert dlg.status_message == "Area calculated."


def test_calculate_area_does_not_overwrite_an_existing_field_when_declined(qtbot, monkeypatch):
    monkeypatch.setattr(
        "spatial_tools.QMessageBox.question",
        lambda *args, **kwargs: QMessageBox.StandardButton.No,
    )
    gdf = one_square()
    dlg = SpatialToolsDialog(gdf)
    dlg.operation_combo.setCurrentText("Calculate Area")
    dlg.area_field.setText("zone")

    _run(qtbot, dlg)

    assert dlg.result_gdf is None
    assert list(gdf["zone"]) == ["A"]


def test_calculate_length_writes_line_length(qtbot):
    dlg = SpatialToolsDialog(ditch())
    dlg.operation_combo.setCurrentText("Calculate Length")
    dlg.length_field.setText("len_m")

    _run(qtbot, dlg)

    assert dlg.result_gdf["len_m"].iloc[0] == pytest.approx(70)
    assert dlg.status_message == "Length calculated."


def _overlay_squares():
    source = one_square()
    overlay = gpd.GeoDataFrame(
        {"plot_id": [1]},
        geometry=[box(5, 0, 15, 10)],
        crs=source.crs,
    )
    return source, overlay


def test_clip_keeps_the_overlapping_part(qtbot, tmp_path):
    source, overlay = _overlay_squares()
    path = tmp_path / "overlay.geojson"
    overlay.to_file(path, driver="GeoJSON")
    dlg = SpatialToolsDialog(source)
    dlg.operation_combo.setCurrentText("Clip")
    dlg.overlay_path.setText(str(path))

    _run(qtbot, dlg)

    assert dlg.result_gdf.geometry.area.sum() == pytest.approx(50)
    assert dlg.status_message == "Clip completed."


def test_intersect_keeps_the_overlapping_part(qtbot, tmp_path):
    source, overlay = _overlay_squares()
    path = tmp_path / "overlay.geojson"
    overlay.to_file(path, driver="GeoJSON")
    dlg = SpatialToolsDialog(source)
    dlg.operation_combo.setCurrentText("Intersect")
    dlg.overlay_path.setText(str(path))

    _run(qtbot, dlg)

    assert len(dlg.result_gdf) == 1
    assert dlg.result_gdf.geometry.area.iloc[0] == pytest.approx(50)
    assert dlg.status_message == "Intersect completed."


def test_union_area_covers_both_inputs_once(qtbot, tmp_path):
    source, overlay = _overlay_squares()
    path = tmp_path / "overlay.geojson"
    overlay.to_file(path, driver="GeoJSON")
    dlg = SpatialToolsDialog(source)
    dlg.operation_combo.setCurrentText("Union")
    dlg.overlay_path.setText(str(path))

    _run(qtbot, dlg)

    assert dlg.result_gdf.geometry.area.sum() == pytest.approx(150)
    assert dlg.status_message == "Union completed."


def test_clip_reprojects_an_overlay_that_uses_another_crs(qtbot, tmp_path):
    source = gpd.GeoDataFrame(
        {"zone": ["A"]},
        geometry=[box(500000, 4600000, 500100, 4600100)],
        crs="EPSG:32615",
    )
    overlay = gpd.GeoDataFrame(
        {"plot_id": [1]},
        geometry=[box(500050, 4600000, 500150, 4600100)],
        crs="EPSG:32615",
    ).to_crs(3857)
    path = tmp_path / "overlay.geojson"
    overlay.to_file(path, driver="GeoJSON")
    dlg = SpatialToolsDialog(source)
    dlg.operation_combo.setCurrentText("Clip")
    dlg.overlay_path.setText(str(path))

    _run(qtbot, dlg)

    assert dlg.result_gdf.geometry.area.sum() == pytest.approx(5000, rel=1e-6)


def test_overlay_without_a_path_warns_and_does_not_run(qtbot, monkeypatch):
    warnings = []
    monkeypatch.setattr(
        "spatial_tools.QMessageBox.warning",
        lambda *args, **kwargs: warnings.append(args),
    )
    dlg = SpatialToolsDialog(one_square())
    dlg.operation_combo.setCurrentText("Clip")
    dlg.overlay_path.setText("  ")

    _run(qtbot, dlg)

    assert dlg.result_gdf is None
    assert warnings
    assert warnings[0][1] == "Missing File"


def test_overlay_with_a_missing_file_reports_the_read_error(qtbot, monkeypatch, tmp_path):
    errors = []
    monkeypatch.setattr(
        "spatial_tools.QMessageBox.critical",
        lambda *args, **kwargs: errors.append(args),
    )
    dlg = SpatialToolsDialog(one_square())
    dlg.operation_combo.setCurrentText("Intersect")
    dlg.overlay_path.setText(str(tmp_path / "missing.geojson"))

    _run(qtbot, dlg)

    assert dlg.result_gdf is None
    assert errors
    assert errors[0][1] == "Error"
    assert "Failed to read overlay layer" in errors[0][2]
