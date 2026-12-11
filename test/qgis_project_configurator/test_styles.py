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

from pathlib import Path
from unittest.mock import MagicMock

from pytest_mock import MockerFixture
from qgis.core import QgsMapLayer, QgsVectorLayer

from qgis_project_configurator.models import (
    DEFAULT_STYLE_CATEGORIES,
    LAYER_STYLE_FILE_PROPERTY,
    StyleExportResult,
)
from qgis_project_configurator.styles import (
    export_layer_styles,
    get_layer_style_path,
    save_style,
)

MODULE = "qgis_project_configurator.styles"


def _make_layer(name: str, style_path: Path | str | None = None) -> QgsVectorLayer:
    layer = QgsVectorLayer("Point?crs=epsg:4326", name, "memory")
    if style_path is not None:
        layer.setCustomProperty(LAYER_STYLE_FILE_PROPERTY, str(style_path))
    return layer


class TestSaveStyle:
    def test_passes_default_categories_and_returns_false_on_failure(
        self,
        tmp_path: Path,
    ) -> None:
        mock_layer = MagicMock()
        mock_layer.saveNamedStyle.return_value = ("Write error", False)
        style_file = tmp_path / "layer_style.qml"

        assert save_style(mock_layer, style_file) is False
        mock_layer.saveNamedStyle.assert_called_once_with(
            uri=str(style_file),
            categories=DEFAULT_STYLE_CATEGORIES,
        )

    def test_creates_parent_dirs_and_saves_selected_categories_to_file(
        self,
        tmp_path: Path,
    ) -> None:
        tracked_path = tmp_path / "tracked.qml"
        source = _make_layer("roads", tracked_path)

        default_qml = tmp_path / "nested" / "default.qml"
        assert save_style(source, default_qml)
        loaded_default = _make_layer("loaded_default")
        assert loaded_default.loadNamedStyle(str(default_qml))[1]
        assert get_layer_style_path(loaded_default) is None

        custom_props_qml = tmp_path / "nested" / "with_custom_props.qml"
        assert save_style(
            source,
            custom_props_qml,
            categories=QgsMapLayer.StyleCategory.CustomProperties,
        )
        loaded_custom = _make_layer("loaded_custom")
        assert loaded_custom.loadNamedStyle(str(custom_props_qml))[1]
        assert get_layer_style_path(loaded_custom) == tracked_path


class TestGetLayerStylePath:
    def test_returns_none_when_missing_or_blank(self) -> None:
        assert get_layer_style_path(_make_layer("missing")) is None
        assert get_layer_style_path(_make_layer("empty", "")) is None
        assert get_layer_style_path(_make_layer("whitespace", "   ")) is None

    def test_returns_trimmed_path_when_configured(self, tmp_path: Path) -> None:
        expected = tmp_path / "roads.qml"
        layer = _make_layer("roads", f"  {expected}  ")

        assert get_layer_style_path(layer) == expected


class TestExportLayerStyles:
    def test_exports_configured_layers(self, tmp_path: Path) -> None:
        countries_qml = tmp_path / "countries.qml"
        rivers_qml = tmp_path / "styles" / "rivers.qml"
        countries = _make_layer("countries", countries_qml)
        rivers = _make_layer("rivers", rivers_qml)

        result = export_layer_styles([countries, rivers])

        assert countries_qml.is_file()
        assert rivers_qml.is_file()
        assert result == StyleExportResult(
            exported_layers=["countries", "rivers"],
            failed_layers={},
        )

    def test_skips_unconfigured_layers_and_exports_remaining(
        self,
        tmp_path: Path,
    ) -> None:
        roads_qml = tmp_path / "roads.qml"
        unstyled = _make_layer("unstyled")
        empty = _make_layer("empty", "")
        roads = _make_layer("roads", roads_qml)

        result = export_layer_styles([unstyled, empty, roads])

        assert roads_qml.is_file()
        assert result == StyleExportResult(
            exported_layers=["roads"],
            failed_layers={
                "unstyled": "No style file configured for layer 'unstyled'.",
                "empty": "No style file configured for layer 'empty'.",
            },
        )

    def test_records_failure_when_saving_style_fails(
        self,
        tmp_path: Path,
        mocker: MockerFixture,
    ) -> None:
        style_file = tmp_path / "roads.qml"
        roads = _make_layer("roads", style_file)
        mocker.patch(f"{MODULE}.save_style", return_value=False)

        result = export_layer_styles([roads])

        assert result == StyleExportResult(
            exported_layers=[],
            failed_layers={
                "roads": f"Failed to save style for 'roads' to '{style_file}'.",
            },
        )
