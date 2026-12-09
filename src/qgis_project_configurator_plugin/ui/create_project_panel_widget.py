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
from pathlib import Path

from qgis.core import (
    QgsProcessingException,  # ty: ignore[unused-ignore-comment, unresolved-import]
)
from qgis.gui import QgsFileWidget, QgsPanelWidget, QgsProcessingParametersGenerator
from qgis.PyQt.QtWidgets import QComboBox, QFormLayout, QLabel, QWidget

from qgis_project_configurator.api import load_config

CUSTOM_GPKG_LABEL = "Custom Geopackage"
DEFAULT_STYLE_VARIANT_LABEL = "Default"


class CreateProjectPanelWidget(QgsPanelWidget, QgsProcessingParametersGenerator):
    """Widget for creating project."""

    def __init__(self, parent: QWidget | None = None) -> None:
        QgsPanelWidget.__init__(self, parent)
        QgsProcessingParametersGenerator.__init__(self)

        self.config: dict[str, typing.Any] | None = None

        self.config_file_widget = QgsFileWidget(self)
        self.config_file_widget.setFilter("YAML files (*.yaml *.yml)")

        self.data_source_combo_box = QComboBox(self)

        self.geopackage_file_label = QLabel("Geopackage", self)
        self.geopackage_file_widget = QgsFileWidget(self)
        self.geopackage_file_widget.setFilter("Geopackage files (*.gpkg)")

        self.style_variant_combo_box = QComboBox(self)

        layout = QFormLayout(self)
        layout.addRow("Configuration file", self.config_file_widget)
        layout.addRow("Data source", self.data_source_combo_box)
        layout.addRow(self.geopackage_file_label, self.geopackage_file_widget)
        layout.addRow("Style variant", self.style_variant_combo_box)

        self.config_file_widget.fileChanged.connect(self._on_config_file_change)
        self.data_source_combo_box.currentTextChanged.connect(
            self._on_data_source_change
        )

        self._set_override_geopackage_visible(visible=False)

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

        data_sources = self.config.get("data_sources") or {}
        style_variants = self.config.get("style_variants") or []

        for data_source_name in data_sources:
            self.data_source_combo_box.addItem(data_source_name)
        self.data_source_combo_box.addItem(CUSTOM_GPKG_LABEL)

        self.style_variant_combo_box.addItem(DEFAULT_STYLE_VARIANT_LABEL, "")
        for variant in style_variants:
            self.style_variant_combo_box.addItem(variant, variant)

    @typing.override
    def setParameters(self, parameters: dict[str | None, typing.Any]) -> None:  # ty: ignore[invalid-explicit-override]
        self.config_file_widget.setFilePath(parameters.get("CONFIG_PATH") or "")

        style_variant = parameters.get("STYLE_VARIANT") or ""
        variant_index = self.style_variant_combo_box.findData(style_variant)
        self.style_variant_combo_box.setCurrentIndex(
            variant_index if variant_index != -1 else 0
        )
        data_source = parameters.get("DATA_SOURCE") or ""
        data_source_index = self.data_source_combo_box.findText(data_source)
        if data_source_index != -1:
            self.data_source_combo_box.setCurrentIndex(data_source_index)
        elif data_source:
            self.data_source_combo_box.setCurrentText(CUSTOM_GPKG_LABEL)
            self.geopackage_file_widget.setFilePath(data_source)

    @typing.override
    def createProcessingParameters(
        self,
        flags: object = None,  # Typing workaround for qgis 3 / 4 compatibility
    ) -> dict[str, typing.Any]:
        try:
            return {
                "CONFIG_PATH": self.config_file_widget.filePath(),
                "STYLE_VARIANT": self.style_variant_combo_box.currentData(),
                "DATA_SOURCE": self._get_current_data_source(),
            }
        except Exception as e:
            msg = f"Invalid parameters: {e}"
            raise QgsProcessingException(msg) from e

    def createAndValidateParameters(  # noqa: N802
        self,
        flags: object = None,  # Typing workaround for qgis 3 / 4 compatibility
    ) -> tuple[dict[str, typing.Any], list[typing.Any]]:
        """QGIS 4.4+ hook called by AlgorithmWidget.runAlgorithm()."""
        return self.createProcessingParameters(flags), []
