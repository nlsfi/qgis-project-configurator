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

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from qgis.core import (
    QgsLayerTreeLayer,
    QgsLayerTreeNode,
    QgsMapLayer,
    QgsProcessingFeedback,
    QgsProject,
)

from qgis_project_configurator.models import (
    DEFAULT_STYLE_CATEGORIES,
    ConfigStyle,
    StyleCategoryFlags,
)
from qgis_project_configurator.styles import save_style
from qgis_project_configurator.yaml_utils import format_template_yaml


@dataclass(frozen=True)
class _StyleFolderConfig:
    """Resolved absolute and config-relative style directories."""

    absolute: Path
    relative: Path


@dataclass(frozen=True)
class StyleExportTarget:
    """Planned style file export for a single layer."""

    layer: QgsMapLayer
    output_path: Path
    layer_config: dict[str, str]


@dataclass(frozen=True)
class TemplatePlan:
    """In-memory representation of an extracted template configuration."""

    config: dict[str, Any]
    output_file: Path
    config_style: ConfigStyle = ConfigStyle.DEFAULT
    styles: tuple[StyleExportTarget, ...] = ()
    style_categories: StyleCategoryFlags = DEFAULT_STYLE_CATEGORIES

    def to_yaml(self) -> str:
        """Render the YAML string to be written."""
        return format_template_yaml(self.config, config_style=self.config_style)

    def planned_files(self) -> list[Path]:
        """List all file paths to be written to."""
        return [self.output_file, *(target.output_path for target in self.styles)]


class _TemplateExtractor:
    """Extract TemplatePlan from a QgsProject."""

    def __init__(  # noqa: PLR0913
        self,
        project: QgsProject,
        output_file: Path,
        *,
        style_folder: Path | None,
        style_categories: StyleCategoryFlags,
        config_style: ConfigStyle,
        feedback: QgsProcessingFeedback,
    ) -> None:
        self._project = project
        self._output_file = output_file
        self._style_categories = style_categories
        self._config_style = config_style
        self._feedback = feedback
        self._style_targets: list[StyleExportTarget] = []

        if style_folder is not None:
            relative = Path(os.path.relpath(style_folder, output_file.parent))
            self._style_folder_config: _StyleFolderConfig | None = _StyleFolderConfig(
                absolute=style_folder,
                relative=relative,
            )
        else:
            self._style_folder_config = None

    def extract(self) -> TemplatePlan:
        layer_tree = self._project.layerTreeRoot()
        if layer_tree is None:
            msg = "Cannot create configuration template: Cannot access layer tree."
            raise RuntimeError(msg)

        config: dict[str, Any] = {
            "data_sources": {
                "<data-source-name>": {
                    "type": "postgis",
                    "service": None,
                    "schema": "public",
                    "geom_column": "geom",
                }
            },
            "layer_tree": self._children_to_config(layer_tree),
            "style_variants": [],
            "project_properties": {},
            "layouts": [],
        }

        return TemplatePlan(
            config=config,
            output_file=self._output_file,
            config_style=self._config_style,
            styles=tuple(self._style_targets),
            style_categories=self._style_categories,
        )

    def _children_to_config(self, parent: QgsLayerTreeNode) -> list[dict[str, Any]]:
        return [
            node_config
            for child in parent.children()
            if (node_config := self._tree_node_to_config(child)) is not None
        ]

    def _tree_node_to_config(self, node: QgsLayerTreeNode) -> dict[str, Any] | None:
        if node.nodeType() == QgsLayerTreeNode.NodeType.NodeGroup:
            if node.customProperty("embedded") == 1:
                return {
                    "embedded_group": node.name(),
                    "source": node.customProperty("embedded_project"),
                }
            return {
                "group": node.name(),
                "children": self._children_to_config(node),
            }

        if isinstance(node, QgsLayerTreeLayer):
            if node.customProperty("embedded") == 1:
                return None
            return self._layer_node_to_config(node)

        return None

    def _layer_node_to_config(
        self,
        node: QgsLayerTreeLayer,
    ) -> dict[str, str] | None:
        layer = node.layer()
        if layer is None:
            self._feedback.pushWarning(
                f"Layer for node '{node.name()}' not resolved. Skipping."
            )
            return None

        data_provider = layer.dataProvider()
        if data_provider is None:
            self._feedback.pushWarning(
                f"Data provider for layer '{node.name()}' not resolved. Skipping."
            )
            return None

        self._feedback.pushInfo(layer.name())

        formatted_style_path = ""
        style_output_path: Path | None = None
        if self._style_folder_config is not None:
            style_filename = f"{layer.name()}.qml"
            style_output_path = self._style_folder_config.absolute / style_filename
            formatted_style_path = _format_relative_style_path(
                self._style_folder_config.relative / style_filename
            )

        uri = data_provider.uri()
        layer_config = {
            "vector_layer": layer.name(),
            "style": formatted_style_path,
            "table": uri.table() or layer.name(),
        }

        if style_output_path is not None:
            self._style_targets.append(
                StyleExportTarget(
                    layer=layer,
                    output_path=style_output_path,
                    layer_config=layer_config,
                )
            )

        return layer_config


def _format_relative_style_path(relative_style_path: Path) -> str:
    posix_path = relative_style_path.as_posix()
    if not posix_path.startswith(("..", "/")):
        return f"./{posix_path}"
    return posix_path


def extract_template(  # noqa: PLR0913
    project: QgsProject,
    output_file: Path,
    *,
    style_folder: Path | None = None,
    style_categories: StyleCategoryFlags = DEFAULT_STYLE_CATEGORIES,
    config_style: ConfigStyle = ConfigStyle.DEFAULT,
    feedback: QgsProcessingFeedback | None = None,
) -> TemplatePlan:
    """Extract a TemplatePlan from a QgsProject."""
    active_feedback = QgsProcessingFeedback() if feedback is None else feedback
    return _TemplateExtractor(
        project,
        output_file,
        style_folder=style_folder,
        style_categories=style_categories,
        config_style=config_style,
        feedback=active_feedback,
    ).extract()


def write_template(
    plan: TemplatePlan,
    *,
    feedback: QgsProcessingFeedback | None = None,
) -> Path:
    """Write a TemplatePlan to files."""
    active_feedback = QgsProcessingFeedback() if feedback is None else feedback

    for target in plan.styles:
        if not save_style(target.layer, target.output_path, plan.style_categories):
            active_feedback.pushWarning(
                f"Failed to save style for layer: {target.layer.name()}"
            )
            target.layer_config["style"] = ""

    plan.output_file.parent.mkdir(parents=True, exist_ok=True)
    plan.output_file.write_text(plan.to_yaml(), encoding="utf-8")
    return plan.output_file


def create_configuration_template(  # noqa: PLR0913
    project: QgsProject,
    output_file: Path,
    *,
    style_folder: Path | None = None,
    style_categories: StyleCategoryFlags = DEFAULT_STYLE_CATEGORIES,
    config_style: ConfigStyle = ConfigStyle.DEFAULT,
    feedback: QgsProcessingFeedback | None = None,
) -> dict[str, Any]:
    """Extract and write a configuration template to files."""
    plan = extract_template(
        project,
        output_file,
        style_folder=style_folder,
        style_categories=style_categories,
        config_style=config_style,
        feedback=feedback,
    )
    write_template(plan, feedback=feedback)
    return plan.config
