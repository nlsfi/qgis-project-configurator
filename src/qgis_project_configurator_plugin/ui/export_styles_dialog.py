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

import functools
import operator
import typing
from collections.abc import Sequence
from dataclasses import dataclass

from qgis.core import QgsMapLayer
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QGroupBox,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from qgis.utils import iface as utils_iface

from qgis_project_configurator.models import (
    LAYER_STYLE_FILE_PROPERTY,
    StyleCategoryFlags,
)
from qgis_project_configurator_plugin.tools.parameters import ExportStylesParams

if typing.TYPE_CHECKING:
    from qgis.gui import QgisInterface


iface = typing.cast("QgisInterface", utils_iface)


@dataclass(frozen=True)
class StyleCategorySelector:
    """Helper for configuring style selection checkboxes."""

    label: str
    style_category_flags: StyleCategoryFlags
    enabled_by_default: bool = False


STYLE_CATEGORY_OPTIONS: tuple[StyleCategorySelector, ...] = (
    StyleCategorySelector(
        "Symbology",
        QgsMapLayer.StyleCategory.Symbology,
        enabled_by_default=True,
    ),
    StyleCategorySelector(
        "3D Symbology",
        QgsMapLayer.StyleCategory.Symbology3D,
    ),
    StyleCategorySelector(
        "Labels", QgsMapLayer.StyleCategory.Labeling, enabled_by_default=True
    ),
    StyleCategorySelector(
        "Fields and Forms",
        QgsMapLayer.StyleCategory.Fields | QgsMapLayer.StyleCategory.Forms,
    ),
    StyleCategorySelector("Rendering and Scale", QgsMapLayer.StyleCategory.Rendering),
    StyleCategorySelector("Diagrams", QgsMapLayer.StyleCategory.Diagrams),
    StyleCategorySelector(
        "Actions and Map Tips",
        QgsMapLayer.StyleCategory.Actions | QgsMapLayer.StyleCategory.MapTips,
    ),
    StyleCategorySelector(
        "Attribute Table and Geometry",
        QgsMapLayer.StyleCategory.AttributeTable
        | QgsMapLayer.StyleCategory.GeometryOptions,
    ),
    StyleCategorySelector(
        "Relations and Legend",
        QgsMapLayer.StyleCategory.Relations | QgsMapLayer.StyleCategory.Legend,
    ),
    StyleCategorySelector(
        "Notes and Custom Properties",
        QgsMapLayer.StyleCategory.Notes | QgsMapLayer.StyleCategory.CustomProperties,
    ),
)


def _get_iface_selected_layers() -> list[QgsMapLayer]:
    layer_tree_view = iface.layerTreeView()
    if layer_tree_view is None:
        msg = "Cannot access layer tree"
        raise RuntimeError(msg)
    return list(layer_tree_view.selectedLayers())


class ExportStylesDialog(QDialog):
    """Display selected layers, target QML paths, and style categories to export."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        layers: Sequence[QgsMapLayer] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Export Layer Styles")
        self.resize(660, 440)

        self._layers = (
            list(layers) if layers is not None else _get_iface_selected_layers()
        )
        self._layers_in_table: list[QgsMapLayer] = []
        self._category_checkboxes: list[tuple[QCheckBox, StyleCategoryFlags]] = []

        self.layers_table = self._create_layers_table()
        self.category_selection = self._create_category_selection()
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Layers to export:", self))
        layout.addWidget(self.layers_table)
        layout.addWidget(self.category_selection)
        layout.addWidget(self.button_box)

        self._populate_layers_table()
        self.layers_table.itemChanged.connect(self._update_ok_button_state)
        self._update_ok_button_state()

    def _create_layers_table(self) -> QTableWidget:
        table = QTableWidget(0, 2, self)
        table.setHorizontalHeaderLabels(["Layer", "Target Style File"])
        table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        if (vertical_header := table.verticalHeader()) is not None:
            vertical_header.setVisible(False)
        if (header := table.horizontalHeader()) is not None:
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        return table

    def _create_category_selection(self) -> QGroupBox:
        group = QGroupBox("Style categories to save", self)
        grid = QGridLayout(group)

        for count, checkbox_config in enumerate(STYLE_CATEGORY_OPTIONS):
            checkbox = QCheckBox(checkbox_config.label, group)
            checkbox.setChecked(checkbox_config.enabled_by_default)
            checkbox.toggled.connect(self._update_ok_button_state)
            row, col = divmod(count, 2)
            grid.addWidget(checkbox, row, col)
            self._category_checkboxes.append(
                (checkbox, checkbox_config.style_category_flags)
            )

        return group

    def _populate_layers_table(self) -> None:
        self.layers_table.setRowCount(len(self._layers))
        for row, layer in enumerate(self._layers):
            self._layers_in_table.append(layer)
            raw_style_path = layer.customProperty(LAYER_STYLE_FILE_PROPERTY)
            style_path = str(raw_style_path).strip() if raw_style_path else ""
            is_exportable = bool(style_path)

            name_item = QTableWidgetItem(layer.name())
            path_text = style_path if is_exportable else "No configured style path"
            path_item = QTableWidgetItem(path_text)
            if is_exportable:
                name_item.setFlags(
                    Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable
                )
                name_item.setCheckState(Qt.CheckState.Checked)
                path_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
                path_item.setToolTip(style_path)
            else:
                name_item.setFlags(Qt.ItemFlag.NoItemFlags)
                name_item.setCheckState(Qt.CheckState.Unchecked)
                path_item.setFlags(Qt.ItemFlag.NoItemFlags)

            self.layers_table.setItem(row, 0, name_item)
            self.layers_table.setItem(row, 1, path_item)

    def _selected_exportable_layers(self) -> list[QgsMapLayer]:
        selected: list[QgsMapLayer] = []
        for row, layer in enumerate(self._layers_in_table):
            item = self.layers_table.item(row, 0)
            if item is not None and item.checkState() == Qt.CheckState.Checked:
                selected.append(layer)
        return selected

    def _selected_style_categories(self) -> StyleCategoryFlags | None:
        checked_flags = [
            flags
            for checkbox, flags in self._category_checkboxes
            if checkbox.isChecked()
        ]
        if not checked_flags:
            return None
        if len(checked_flags) == len(self._category_checkboxes):
            return QgsMapLayer.StyleCategory.AllStyleCategories
        return functools.reduce(operator.ior, checked_flags)

    def _update_ok_button_state(self) -> None:
        ok_button = self.button_box.button(QDialogButtonBox.StandardButton.Ok)
        if ok_button is None:
            return
        can_export = (
            len(self._selected_exportable_layers()) >= 1
            and self._selected_style_categories() is not None
        )
        ok_button.setEnabled(can_export)

    def get_params(self) -> ExportStylesParams:
        """Return the checked layers and combined style categories."""
        categories = self._selected_style_categories()
        if categories is None:
            categories = QgsMapLayer.StyleCategory.AllStyleCategories
        return ExportStylesParams(
            selected_layers=self._selected_exportable_layers(),
            style_categories=categories,
        )
