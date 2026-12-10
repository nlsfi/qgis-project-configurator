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

import yaml
from qgis.core import (
    QgsLayerTreeLayer,
    QgsLayerTreeNode,
    QgsProcessingFeedback,
    QgsProject,
)

from qgis_project_configurator.models import (
    DEFAULT_STYLE_CATEGORIES,
    ConfigStyle,
    StyleCategoryFlags,
)
from qgis_project_configurator.styles import save_style


@dataclass
class _StyleFolderConfig:
    """Style folder config."""

    absolute: Path
    relative: Path


def create_configuration_template(  # noqa: PLR0913
    project: QgsProject,
    output_file: Path,
    *,
    style_folder: Path | None = None,
    style_categories: StyleCategoryFlags = DEFAULT_STYLE_CATEGORIES,
    config_style: ConfigStyle = ConfigStyle.DEFAULT,
    feedback: QgsProcessingFeedback | None = None,
) -> dict:
    """Create a config template."""
    feedback = QgsProcessingFeedback() if feedback is None else feedback
    layer_tree = project.layerTreeRoot()
    if layer_tree is None:
        msg = "Cannot create configuration template: Cannot access layer tree."
        raise RuntimeError(msg)

    if style_folder:
        style_folder.mkdir(parents=True, exist_ok=True)

        relative = Path(os.path.relpath(style_folder, output_file.parent))
        style_folder_config = _StyleFolderConfig(style_folder, relative)
    else:
        style_folder_config = None

    config = {
        "data_sources": {
            "<data-source-name>": {
                "type": "postgis",
                "service": None,
                "schema": "public",
                "geom_column": "geom",
            }
        },
        "layer_tree": [
            config
            for node in layer_tree.children()
            if (
                config := _tree_node_to_config(
                    node, style_folder_config, style_categories, feedback
                )
            )
            is not None
        ],
        "style_variants": [],
        "project_properties": {},
        "layouts": [],
    }

    _write_to_yaml(config, output_file, config_style)

    return config


def _embedded_node_to_config(node: QgsLayerTreeNode) -> dict[str, Any]:
    return {
        "embedded_group": node.name(),
        "source": node.customProperty("embedded_project"),
    }


def _group_node_to_config(
    node: QgsLayerTreeNode,
    style_folder_config: _StyleFolderConfig | None,
    style_categories: StyleCategoryFlags,
    feedback: QgsProcessingFeedback,
) -> dict[str, Any]:
    return {
        "group": node.name(),
        "children": [
            config
            for n in node.children()
            if (
                config := _tree_node_to_config(
                    n, style_folder_config, style_categories, feedback
                )
            )
            is not None
        ],
    }


def _layer_node_to_config(
    node: QgsLayerTreeLayer,
    style_folder_config: _StyleFolderConfig | None,
    style_categories: StyleCategoryFlags,
    feedback: QgsProcessingFeedback,
) -> dict[str, str] | None:
    layer = node.layer()
    if layer is None:
        feedback.pushWarning(
            f"Layer for node '{node.name()}' could not be resolved. Skipping."
        )
        return None
    feedback.pushInfo(layer.name())

    formatted_style_path = ""
    if style_folder_config:
        style_filename = f"{layer.name()}.qml"
        style_save_success = save_style(
            layer, style_folder_config.absolute / style_filename, style_categories
        )
        if style_save_success:
            posix_path = Path(style_folder_config.relative / style_filename).as_posix()
            # Prefix path with ./ if path beginning is not already explicit
            if not posix_path.startswith(("..", "/")):
                formatted_style_path = f"./{posix_path}"
            # Path already has a prefix, keep as is: This keeps the path clean
            # if styles are above the config file in the directory tree (..) or
            # in the theoretical case of an absolute path (/)
            else:
                formatted_style_path = posix_path
        else:
            feedback.pushWarning(f"Failed to save style for layer: {layer.name()}")

    data_provider = layer.dataProvider()
    if data_provider is None:
        feedback.pushWarning(
            f"Data provider for layer '{node.name()}' could not be resolved. Skipping."
        )
        return None
    uri = data_provider.uri()
    return {
        "vector_layer": layer.name(),
        "style": formatted_style_path,
        "table": uri.table() or layer.name(),
    }


def _tree_node_to_config(
    node: QgsLayerTreeNode,
    style_folder_config: _StyleFolderConfig | None,
    style_categories: StyleCategoryFlags,
    feedback: QgsProcessingFeedback,
) -> dict | None:
    if node.nodeType() == QgsLayerTreeNode.NodeType.NodeGroup:
        if node.customProperty("embedded") == 1:
            return _embedded_node_to_config(node)
        return _group_node_to_config(
            node, style_folder_config, style_categories, feedback
        )
    if isinstance(
        node, QgsLayerTreeLayer
    ):  # same as node.nodeType() == QgsLayerTreeNode.NodeType.NodeLayer:
        if node.customProperty("embedded") == 1:
            return None  # Are there actually any single embedded layers?
        return _layer_node_to_config(
            node, style_folder_config, style_categories, feedback
        )

    return None


def _write_to_yaml(
    config: dict[str, Any],
    output_file: Path,
    config_style: ConfigStyle,
) -> None:

    class CustomDumper(yaml.SafeDumper):
        pass

    # A custom representer to enable more compact flow style for layers
    def dynamic_dict_representer(
        dumper: yaml.SafeDumper, data: dict[str, Any]
    ) -> yaml.nodes.MappingNode:
        is_layer = "vector_layer" in data
        is_compact = is_layer and config_style == ConfigStyle.COMPACT_LAYERS
        return dumper.represent_mapping(
            "tag:yaml.org,2002:map",
            data,
            flow_style=is_compact,
        )

    CustomDumper.add_representer(dict, dynamic_dict_representer)

    with output_file.open("w") as yaml_file:
        yaml.dump(
            config,
            yaml_file,
            Dumper=CustomDumper,
            sort_keys=False,
            default_flow_style=False,
            width=float("inf"),
        )
