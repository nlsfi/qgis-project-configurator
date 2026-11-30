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
from pathlib import Path

from qgis.core import (
    QgsProcessingException,  # ty: ignore[unused-ignore-comment, unresolved-import]
)
from qgis.gui import QgsFileWidget, QgsPanelWidget, QgsProcessingParametersGenerator
from qgis.PyQt import uic
from qgis.PyQt.QtWidgets import QComboBox, QLabel, QWidget

from qgis_project_configurator.yaml_loader import load_config

ui_path = resources.files(__package__) / "create_project_panel_widget.ui"
CreateProjectPanelWidgetBase, _ = uic.loadUiType(ui_path)

LOGGER = logging.getLogger(__name__)

CUSTOM_GPKG_LABEL = "Custom Geopackage"


class CreateProjectPanelWidget(
    QgsPanelWidget,
    QgsProcessingParametersGenerator,
    CreateProjectPanelWidgetBase,
):
    """Widget for creating project."""

    config_file_widget: QgsFileWidget
    data_source_combo_box: QComboBox
    style_variant_combo_box: QComboBox
    geopackage_file_widget: QgsFileWidget
    geopackage_file_label: QLabel

    def __init__(self, parent: QWidget | None) -> None:
        QgsPanelWidget.__init__(self, parent)
        QgsProcessingParametersGenerator.__init__(self)
        self.setupUi(self)

        self.config: dict | None = None

        # Widget configurations
        self.geopackage_file_widget.setFilter("Geopackage files (*.gpkg)")
        self.config_file_widget.setFilter("YAML files (*.yaml *.yml)")

        self.config_file_widget.fileChanged.connect(self._on_config_file_change)
        self.data_source_combo_box.currentTextChanged.connect(
            self._on_data_source_change
        )

        # Form initialization
        self.geopackage_file_widget.hide()
        self.geopackage_file_label.hide()

    def _on_config_file_change(self, config_file: str) -> None:
        if config_file and Path(config_file).exists():
            self.config = load_config(Path(config_file))
        else:
            self.config = None
        self._populate_combo_boxes()

    def _set_override_geopackage_visible(self, visible: bool) -> None:  # noqa: FBT001
        self.geopackage_file_label.setVisible(visible)
        self.geopackage_file_widget.setVisible(visible)

    def _on_data_source_change(self) -> None:
        self._set_override_geopackage_visible(self._is_geopackage_override_used())

    def _is_geopackage_override_used(self) -> bool:
        return self.data_source_combo_box.currentText() == CUSTOM_GPKG_LABEL

    def _get_current_data_source(self) -> str:
        if self._is_geopackage_override_used():
            return self.geopackage_file_widget.filePath()
        return self.data_source_combo_box.currentText()

    def _populate_combo_boxes(self) -> None:
        self.data_source_combo_box.clear()
        self.style_variant_combo_box.clear()
        if self.config is None:
            return

        data_sources = self.config.get("data_sources", {})
        style_variants = self.config.get("style_variants", {})

        for data_source_name in data_sources:
            self.data_source_combo_box.addItem(data_source_name)
        self.data_source_combo_box.addItem(CUSTOM_GPKG_LABEL)

        for version in style_variants:
            self.style_variant_combo_box.addItem(version)

    @typing.override
    def setParameters(self, parameters: dict[str | None, typing.Any]) -> None:  # type: ignore[reportGeneralTypeIssues]
        self.config_file_widget.setFilePath(parameters.get("CONFIG_PATH", ""))
        self.style_variant_combo_box.setCurrentText(parameters.get("STYLE_VARIANT", ""))

        data_source = parameters.get("DATA_SOURCE", "")
        data_source_index = self.data_source_combo_box.findText(data_source)
        if data_source_index != -1:
            self.data_source_combo_box.setCurrentIndex(data_source_index)
        else:
            self.data_source_combo_box.setCurrentText(CUSTOM_GPKG_LABEL)

    @typing.override
    def createProcessingParameters(
        self,
        flags: object = None,  # Typing workaround for qgis 3 / 4 compatibility
    ) -> dict[str, typing.Any]:
        try:
            return {
                "CONFIG_PATH": self.config_file_widget.filePath(),
                "STYLE_VARIANT": self.style_variant_combo_box.currentText(),
                "DATA_SOURCE": self._get_current_data_source(),
            }
        except Exception as e:
            msg = f"Invalid parameters: {e}"
            raise QgsProcessingException(msg) from e

    def createAndValidateParameters(  # noqa:, N802
        self,
        flags: object = None,  # Typing workaround for qgis 3 / 4 compatibility
    ) -> tuple[dict[str, typing.Any], list[typing.Any]]:
        """QGIS 4.4+ hook called by AlgorithmWidget.runAlgorithm()."""
        return self.createProcessingParameters(flags), []
