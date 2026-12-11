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

import typing

from qgis.PyQt.QtWidgets import QDialog
from qgis.utils import iface as utils_iface
from qgis_plugin_tools.tools.messages import MsgBar

from qgis_project_configurator.api import export_layer_styles
from qgis_project_configurator.models import StyleExportResult
from qgis_project_configurator_plugin.ui.export_styles_dialog import ExportStylesDialog

if typing.TYPE_CHECKING:
    from qgis.gui import QgisInterface

iface = typing.cast("QgisInterface", utils_iface)


def _notify_export_result(result: StyleExportResult) -> None:
    exported_count = len(result.exported_layers)
    failure_details = "\n".join(result.failed_layers.values())

    if exported_count > 0 and not result.failed_layers:
        noun = "layer" if exported_count == 1 else "layers"
        MsgBar.info(
            f"Exported styles for {exported_count} {noun}.",
            success=True,
        )
    elif exported_count > 0 and result.failed_layers:
        failed_count = len(result.failed_layers)
        MsgBar.warning(
            f"Exported {exported_count} style(s), failed for {failed_count} layer(s).",
            details=failure_details,
        )
    elif result.failed_layers:
        MsgBar.error(
            "Failed to export layer styles.",
            details=failure_details,
        )


def export_styles() -> None:
    """Open the export dialog and write styles for selected layers."""
    dialog = ExportStylesDialog(iface.mainWindow())
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return

    params = dialog.get_params()
    result = export_layer_styles(
        layers=params.selected_layers,
        categories=params.style_categories,
    )
    _notify_export_result(result)
