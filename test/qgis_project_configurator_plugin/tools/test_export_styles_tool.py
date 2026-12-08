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

from typing import TYPE_CHECKING

import pytest
from pytest_mock import MockerFixture
from qgis.core import QgsMapLayer, QgsVectorLayer
from qgis.PyQt.QtWidgets import QDialog

from qgis_project_configurator_plugin.tools.export_styles import export_styles
from qgis_project_configurator_plugin.tools.parameters import ExportStylesParams

if TYPE_CHECKING:
    from qgis.gui import QgisInterface

MODULE = "qgis_project_configurator_plugin.tools.export_styles"


class TestExportStylesTool:
    def test_raises_when_main_window_is_unavailable(
        self,
        mocker: MockerFixture,
        qgis_iface: "QgisInterface",
    ) -> None:
        mocker.patch.object(qgis_iface, "mainWindow", return_value=None)

        with pytest.raises(RuntimeError, match="Cannot access main window"):
            export_styles()

    def test_exports_selected_layers_when_dialog_accepted(
        self,
        mocker: MockerFixture,
        qgis_iface: "QgisInterface",
    ) -> None:
        layer = QgsVectorLayer("Point?crs=epsg:4326", "roads", "memory")
        categories = (
            QgsMapLayer.StyleCategory.Symbology | QgsMapLayer.StyleCategory.Labeling
        )
        mock_dialog_cls = mocker.patch(f"{MODULE}.ExportStylesDialog")
        mock_dialog = mock_dialog_cls.return_value
        mock_dialog.exec.return_value = QDialog.DialogCode.Accepted
        mock_dialog.get_params.return_value = ExportStylesParams(
            selected_layers=[layer],
            style_categories=categories,
        )
        mock_export = mocker.patch(f"{MODULE}.export_layer_styles")

        export_styles()

        mock_dialog_cls.assert_called_once_with(qgis_iface.mainWindow())
        mock_export.assert_called_once_with(
            layers=[layer],
            categories=categories,
        )

    def test_does_not_export_when_dialog_cancelled(
        self,
        mocker: MockerFixture,
    ) -> None:
        mock_dialog_cls = mocker.patch(f"{MODULE}.ExportStylesDialog")
        mock_dialog_cls.return_value.exec.return_value = QDialog.DialogCode.Rejected
        mock_export = mocker.patch(f"{MODULE}.export_layer_styles")

        export_styles()

        mock_dialog_cls.return_value.get_params.assert_not_called()
        mock_export.assert_not_called()
