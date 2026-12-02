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
import typing
from importlib import resources

from qgis.PyQt import uic
from qgis.PyQt.QtWidgets import QDialog, QDialogButtonBox, QListWidget, QWidget
from qgis.utils import iface as utils_iface
from qgis_plugin_tools.tools.resources import plugin_name

from qgis_project_configurator_plugin.tools.parameters import ExportStylesParams

if typing.TYPE_CHECKING:
    from qgis.gui import QgisInterface

iface = typing.cast("QgisInterface", utils_iface)

ui_path = resources.files(__package__) / "export_styles_dialog.ui"
ExportStylesDialogBase, _ = uic.loadUiType(ui_path)

LOGGER = logging.getLogger(plugin_name())


class ExportStylesDialog(QDialog, ExportStylesDialogBase):  # type: ignore [valid-type, misc]
    """Display selected layers and configure style export parameters."""

    button_box: QDialogButtonBox
    selected_layers_list_widget: QListWidget

    def __init__(self, parent: QWidget | None) -> None:
        super().__init__(parent)
        self.setupUi(self)

        layer_tree_view = iface.layerTreeView()
        if layer_tree_view is None:
            msg = "Cannot access layer tree"
            raise RuntimeError(msg)
        self.selected_layers = layer_tree_view.selectedLayers()
        self._populate_selected_layers_list()

    def _populate_selected_layers_list(self) -> None:
        for layer in self.selected_layers:
            self.selected_layers_list_widget.addItem(layer.name())

    def get_params(self) -> ExportStylesParams:
        """Get parameters for style export."""
        return ExportStylesParams(self.selected_layers)
