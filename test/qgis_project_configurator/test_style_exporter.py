# Copyright (C) 2026 QGIS Project Configurator Contributors.
#
#
# This file is part of QGIS Project Configurator.
#
# QGIS Project Configurator is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 2 of the License, or
# (at your option) any later version.
#
# QGIS Project Configurator is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with QGIS Project Configurator.  If not, see <https://www.gnu.org/licenses/>.

import logging
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from pytest_mock import MockerFixture
from qgis.core import (
    QgsMapLayer,
    QgsMarkerSymbol,
    QgsSingleSymbolRenderer,
    QgsVectorLayer,
)
from qgis.PyQt.QtGui import QColor

from qgis_project_configurator.models import LAYER_STYLE_FILE_PROPERTY
from qgis_project_configurator.style_exporter import export_layer_styles, save_style

MODULE = "qgis_project_configurator.style_exporter"


def _make_layer(name: str, style_file: Path | None = None) -> QgsVectorLayer:
    layer = QgsVectorLayer("Point?crs=epsg:4326", name, "memory")
    if style_file is not None:
        layer.setCustomProperty(LAYER_STYLE_FILE_PROPERTY, str(style_file))
    return layer


class TestSaveStyle:
    def test_exports_symbology_and_creates_parent_dirs(self, tmp_path: Path) -> None:
        qml_path = tmp_path / "nested" / "points.qml"

        source = _make_layer("source")
        symbol = QgsMarkerSymbol()
        symbol.setColor(QColor("#ff0000"))
        source.setRenderer(QgsSingleSymbolRenderer(symbol))
        source.setOpacity(0.35)

        assert save_style(source, qml_path) is True
        assert qml_path.is_file()

        target = _make_layer("target")
        _msg, loaded = target.loadNamedStyle(str(qml_path))
        assert loaded

        renderer = target.renderer()
        assert isinstance(renderer, QgsSingleSymbolRenderer)
        loaded_symbol = renderer.symbol()
        assert loaded_symbol is not None
        assert loaded_symbol.color().name().lower() == "#ff0000"
        assert target.opacity() == pytest.approx(1.0)  # Rendering not saved by default

    def test_passes_symbology_and_labeling_flags_and_returns_false_on_failure(
        self, tmp_path: Path
    ) -> None:
        mock_layer = MagicMock()
        mock_layer.saveNamedStyle.return_value = ("Write error", False)
        style_file = tmp_path / "layer_style.qml"

        assert save_style(mock_layer, style_file) is False
        expected_categories = (
            QgsMapLayer.StyleCategory.Symbology | QgsMapLayer.StyleCategory.Labeling
        )
        mock_layer.saveNamedStyle.assert_called_once_with(
            str(style_file), expected_categories
        )


class TestExportLayerStyles:
    def test_exports_qml_files_for_layers_with_style_property(
        self, tmp_path: Path
    ) -> None:
        countries_qml = tmp_path / "countries.qml"
        rivers_qml = tmp_path / "styles" / "rivers.qml"

        countries = _make_layer("countries", countries_qml)
        rivers = _make_layer("rivers", rivers_qml)

        export_layer_styles([countries, rivers])

        assert countries_qml.is_file()
        assert rivers_qml.is_file()

    def test_skips_layers_without_style_property_and_exports_remaining(
        self,
        tmp_path: Path,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        roads_qml = tmp_path / "roads.qml"
        unstyled = _make_layer("unstyled")
        empty_prop = _make_layer("empty")
        empty_prop.setCustomProperty(LAYER_STYLE_FILE_PROPERTY, "")
        roads = _make_layer("roads", roads_qml)

        with caplog.at_level(logging.ERROR, logger=MODULE):
            export_layer_styles([unstyled, empty_prop, roads])

        assert roads_qml.is_file()
        assert "No style file configured for layer unstyled" in caplog.text
        assert "No style file configured for layer empty" in caplog.text

    def test_logs_error_when_saving_style_fails(
        self,
        tmp_path: Path,
        mocker: MockerFixture,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        style_file = tmp_path / "roads.qml"
        roads = _make_layer("roads", style_file)
        mocker.patch(f"{MODULE}.save_style", return_value=False)

        with caplog.at_level(logging.ERROR, logger=MODULE):
            export_layer_styles([roads])

        assert f"Failed to save style for roads ({style_file})" in caplog.text
