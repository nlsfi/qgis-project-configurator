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

from pytest_mock import MockerFixture
from qgis.core import QgsMapLayer, QgsVectorLayer
from qgis.PyQt.QtWidgets import QDialog

from qgis_project_configurator.models import StyleExportResult
from qgis_project_configurator_plugin.tools.export_styles import export_styles
from qgis_project_configurator_plugin.tools.parameters import ExportStylesParams

if TYPE_CHECKING:
    from qgis.gui import QgisInterface

MODULE = "qgis_project_configurator_plugin.tools.export_styles"


class TestExportStylesTool:
    def test_does_not_export_when_dialog_rejected(
        self,
        mocker: MockerFixture,
        qgis_iface: "QgisInterface",
    ) -> None:
        mock_dialog_cls = mocker.patch(f"{MODULE}.ExportStylesDialog")
        mock_dialog_cls.return_value.exec.return_value = QDialog.DialogCode.Rejected
        mock_export = mocker.patch(f"{MODULE}.export_layer_styles")
        mock_msg_bar = mocker.patch(f"{MODULE}.MsgBar")

        export_styles()

        mock_dialog_cls.assert_called_once_with(qgis_iface.mainWindow())
        mock_export.assert_not_called()
        mock_msg_bar.info.assert_not_called()
        mock_msg_bar.warning.assert_not_called()
        mock_msg_bar.error.assert_not_called()

    def test_displays_success_message_when_all_layers_exported(
        self,
        mocker: MockerFixture,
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
        mock_export = mocker.patch(
            f"{MODULE}.export_layer_styles",
            return_value=StyleExportResult(exported_layers=["roads"], failed_layers={}),
        )
        mock_msg_bar = mocker.patch(f"{MODULE}.MsgBar")

        export_styles()

        mock_export.assert_called_once_with(
            layers=[layer],
            categories=categories,
        )
        mock_msg_bar.info.assert_called_once_with(
            "Exported styles for 1 layer.",
            success=True,
        )

    def test_displays_warning_with_details_on_partial_failure(
        self,
        mocker: MockerFixture,
    ) -> None:
        mock_dialog_cls = mocker.patch(f"{MODULE}.ExportStylesDialog")
        mock_dialog = mock_dialog_cls.return_value
        mock_dialog.exec.return_value = QDialog.DialogCode.Accepted
        mock_dialog.get_params.return_value = ExportStylesParams(
            selected_layers=[],
            style_categories=QgsMapLayer.StyleCategory.Symbology,
        )
        mocker.patch(
            f"{MODULE}.export_layer_styles",
            return_value=StyleExportResult(
                exported_layers=["roads"],
                failed_layers={"buildings": "Failed to save style for 'buildings'."},
            ),
        )
        mock_msg_bar = mocker.patch(f"{MODULE}.MsgBar")

        export_styles()

        mock_msg_bar.warning.assert_called_once_with(
            "Exported 1 style(s), failed for 1 layer(s).",
            details="Failed to save style for 'buildings'.",
        )

    def test_displays_error_with_details_when_all_exports_fail(
        self,
        mocker: MockerFixture,
    ) -> None:
        mock_dialog_cls = mocker.patch(f"{MODULE}.ExportStylesDialog")
        mock_dialog = mock_dialog_cls.return_value
        mock_dialog.exec.return_value = QDialog.DialogCode.Accepted
        mock_dialog.get_params.return_value = ExportStylesParams(
            selected_layers=[],
            style_categories=QgsMapLayer.StyleCategory.Symbology,
        )
        mocker.patch(
            f"{MODULE}.export_layer_styles",
            return_value=StyleExportResult(
                exported_layers=[],
                failed_layers={
                    "roads": "Reason A",
                    "buildings": "Reason B",
                },
            ),
        )
        mock_msg_bar = mocker.patch(f"{MODULE}.MsgBar")

        export_styles()

        mock_msg_bar.error.assert_called_once_with(
            "Failed to export layer styles.",
            details="Reason A\nReason B",
        )
