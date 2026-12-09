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
from typing import TYPE_CHECKING

import pytest
from pytest_mock import MockerFixture
from qgis.core import QgsMapLayer, QgsVectorLayer
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QCheckBox, QDialogButtonBox, QPushButton

from qgis_project_configurator.models import (
    DEFAULT_STYLE_CATEGORIES,
    LAYER_STYLE_FILE_PROPERTY,
)
from qgis_project_configurator_plugin.tools.parameters import ExportStylesParams
from qgis_project_configurator_plugin.ui.export_styles_dialog import ExportStylesDialog

if TYPE_CHECKING:
    from pytestqt.qtbot import QtBot

MODULE = "qgis_project_configurator_plugin.ui.export_styles_dialog"


def _make_layer(name: str, style_path: Path | None = None) -> QgsVectorLayer:
    layer = QgsVectorLayer("Point?crs=epsg:4326", name, "memory")
    if style_path is not None:
        layer.setCustomProperty(LAYER_STYLE_FILE_PROPERTY, str(style_path))
    return layer


def _ok_button(dialog: ExportStylesDialog) -> QPushButton:
    button = dialog.button_box.button(QDialogButtonBox.StandardButton.Ok)
    assert button is not None
    return button


def _checkboxes_by_label(dialog: ExportStylesDialog) -> dict[str, QCheckBox]:
    return {
        checkbox.text(): checkbox
        for checkbox in dialog.category_selection.findChildren(QCheckBox)
    }


class TestExportStylesDialogLayersTable:
    def test_populates_exportable_and_unconfigured_layers(
        self,
        tmp_path: Path,
        qtbot: "QtBot",
    ) -> None:
        roads_style = tmp_path / "roads.qml"
        configured = _make_layer("roads", roads_style)
        unconfigured = _make_layer("temp_notes")

        dialog = ExportStylesDialog(layers=[configured, unconfigured])
        qtbot.addWidget(dialog)

        assert dialog.layers_table.rowCount() == 2

        roads_name = dialog.layers_table.item(0, 0)
        roads_path = dialog.layers_table.item(0, 1)
        assert roads_name is not None
        assert roads_path is not None
        assert roads_name.text() == "roads"
        assert roads_name.checkState() == Qt.CheckState.Checked
        assert bool(roads_name.flags() & Qt.ItemFlag.ItemIsEnabled)
        assert bool(roads_name.flags() & Qt.ItemFlag.ItemIsUserCheckable)
        assert roads_path.text() == str(roads_style)
        assert roads_path.toolTip() == str(roads_style)

        notes_name = dialog.layers_table.item(1, 0)
        notes_path = dialog.layers_table.item(1, 1)
        assert notes_name is not None
        assert notes_path is not None
        assert notes_name.text() == "temp_notes"
        assert notes_name.checkState() == Qt.CheckState.Unchecked
        assert notes_name.flags() == Qt.ItemFlag.NoItemFlags
        assert notes_path.text() == "No configured style path"

    def test_unchecking_layer_excludes_it_from_params(
        self,
        tmp_path: Path,
        qtbot: "QtBot",
    ) -> None:
        roads = _make_layer("roads", tmp_path / "roads.qml")
        buildings = _make_layer("buildings", tmp_path / "buildings.qml")

        dialog = ExportStylesDialog(layers=[roads, buildings])
        qtbot.addWidget(dialog)

        roads_item = dialog.layers_table.item(0, 0)
        assert roads_item is not None
        roads_item.setCheckState(Qt.CheckState.Unchecked)

        assert dialog.get_params().selected_layers == [buildings]


class TestExportStylesDialogCategoriesAndValidation:
    def test_defaults_to_default_style_categories(
        self,
        tmp_path: Path,
        qtbot: "QtBot",
    ) -> None:
        roads = _make_layer("roads", tmp_path / "roads.qml")
        dialog = ExportStylesDialog(layers=[roads])
        qtbot.addWidget(dialog)

        assert dialog.get_params() == ExportStylesParams(
            selected_layers=[roads],
            style_categories=DEFAULT_STYLE_CATEGORIES,
        )
        assert _ok_button(dialog).isEnabled() is True

    def test_combines_checked_category_flags(
        self,
        tmp_path: Path,
        qtbot: "QtBot",
    ) -> None:
        roads = _make_layer("roads", tmp_path / "roads.qml")
        dialog = ExportStylesDialog(layers=[roads])
        qtbot.addWidget(dialog)

        checkboxes = _checkboxes_by_label(dialog)
        checkboxes["Labels"].setChecked(False)
        checkboxes["Fields and Forms"].setChecked(True)

        expected = (
            QgsMapLayer.StyleCategory.Symbology
            | QgsMapLayer.StyleCategory.Fields
            | QgsMapLayer.StyleCategory.Forms
        )
        assert dialog.get_params().style_categories == expected

    def test_selecting_all_categories_returns_all_style_categories(
        self,
        tmp_path: Path,
        qtbot: "QtBot",
    ) -> None:
        roads = _make_layer("roads", tmp_path / "roads.qml")
        dialog = ExportStylesDialog(layers=[roads])
        qtbot.addWidget(dialog)

        for checkbox in _checkboxes_by_label(dialog).values():
            checkbox.setChecked(True)

        assert (
            dialog.get_params().style_categories
            == QgsMapLayer.StyleCategory.AllStyleCategories
        )

    def test_disables_ok_when_no_exportable_layers_present(
        self,
        qtbot: "QtBot",
    ) -> None:
        unconfigured = _make_layer("temp_notes")
        dialog = ExportStylesDialog(layers=[unconfigured])
        qtbot.addWidget(dialog)

        assert _ok_button(dialog).isEnabled() is False

    def test_disables_ok_when_all_layers_unchecked_and_reenables_when_checked(
        self,
        tmp_path: Path,
        qtbot: "QtBot",
    ) -> None:
        roads = _make_layer("roads", tmp_path / "roads.qml")
        dialog = ExportStylesDialog(layers=[roads])
        qtbot.addWidget(dialog)

        roads_item = dialog.layers_table.item(0, 0)
        assert roads_item is not None

        roads_item.setCheckState(Qt.CheckState.Unchecked)
        assert _ok_button(dialog).isEnabled() is False

        roads_item.setCheckState(Qt.CheckState.Checked)
        assert _ok_button(dialog).isEnabled() is True

    def test_disables_ok_when_all_categories_unchecked(
        self,
        tmp_path: Path,
        qtbot: "QtBot",
    ) -> None:
        roads = _make_layer("roads", tmp_path / "roads.qml")
        dialog = ExportStylesDialog(layers=[roads])
        qtbot.addWidget(dialog)

        for checkbox in _checkboxes_by_label(dialog).values():
            checkbox.setChecked(False)

        assert _ok_button(dialog).isEnabled() is False


class TestExportStylesDialogIfaceFallback:
    def test_reads_selected_layers_from_iface_when_layers_not_passed(
        self,
        tmp_path: Path,
        mocker: MockerFixture,
        qtbot: "QtBot",
    ) -> None:
        roads = _make_layer("roads", tmp_path / "roads.qml")
        mock_tree_view = mocker.MagicMock()
        mock_tree_view.selectedLayers.return_value = [roads]
        mocker.patch(f"{MODULE}.iface.layerTreeView", return_value=mock_tree_view)

        dialog = ExportStylesDialog()
        qtbot.addWidget(dialog)

        assert dialog.get_params().selected_layers == [roads]

    def test_raises_when_layer_tree_view_unavailable(
        self,
        mocker: MockerFixture,
    ) -> None:
        mocker.patch(f"{MODULE}.iface.layerTreeView", return_value=None)

        with pytest.raises(RuntimeError, match="Cannot access layer tree"):
            ExportStylesDialog()
