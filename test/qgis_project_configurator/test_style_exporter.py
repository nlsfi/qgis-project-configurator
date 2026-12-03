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

from qgis.core import QgsMapLayer

from qgis_project_configurator.style_exporter import save_style

MODULE = "qgis_project_configurator.style_exporter"


class TestSaveStyle:
    def test_save_style_calls_layer_with_correct_flags_and_returns_bool(
        self, tmp_path: Path
    ):
        mock_layer = MagicMock()
        mock_layer.saveNamedStyle.return_value = ("Style saved successfully", True)
        style_file = tmp_path / "layer_style.qml"

        result = save_style(mock_layer, style_file)

        assert result is True
        expected_categories = (
            QgsMapLayer.StyleCategory.Symbology | QgsMapLayer.StyleCategory.Labeling
        )
        mock_layer.saveNamedStyle.assert_called_once_with(
            str(style_file), expected_categories
        )
