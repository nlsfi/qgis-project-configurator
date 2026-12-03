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
from pathlib import Path

from qgis.core import (
    QgsDataSourceUri,
    QgsLayerTree,
    QgsLayerTreeGroup,
    QgsMapLayer,
    QgsProcessingFeedback,
    QgsProject,
    QgsVectorLayer,
)

from qgis_project_configurator.map_theme_manager import MapThemeManager
from qgis_project_configurator.models import (
    LAYER_STYLE_FILE_PROPERTY,
    CompiledConfig,
    EmbeddedLayerGroup,
    GpkgSource,
    LayerGroup,
    LayerTreeNode,
    MapThemeNames,
    PostgisSource,
    Scale,
    VectorLayer,
)
from qgis_project_configurator.runtime_profiler import profile_function, profiler

NON_BREAK_SPACE = "\xa0"

LOGGER = logging.getLogger(__name__)


class LayerManager:
    """Manage QGIS map layers."""

    def __init__(
        self,
        project: QgsProject,
        config: CompiledConfig,
        map_theme_manager: MapThemeManager,
        *,
        store_metadata: bool = False,
    ) -> None:
        self.project = project
        self.config = config
        self.layers_by_map_themes: dict[str, list[QgsMapLayer]] = {}
        self.map_theme_manager = map_theme_manager
        self.store_metadata = store_metadata

        self._map_layer_count = self.config.count_map_layers()
        self._added_map_layers = 0

    def _progress(self) -> float:
        return (
            self._added_map_layers / self._map_layer_count * 100
            if self._map_layer_count
            else 0
        )

    def _load_postgis_layer(
        self, layer_name: str, source: PostgisSource
    ) -> QgsVectorLayer:
        uri = QgsDataSourceUri()
        uri.setParam("service", source.service)
        uri.setDataSource(
            source.schema,
            source.table,
            source.geom_column,
        )
        return QgsVectorLayer(
            path=uri.uri(expandAuthConfig=False),
            baseName=layer_name,
            providerLib="postgres",
        )

    def _load_gpkg_layer(self, layer_name: str, source: GpkgSource) -> QgsVectorLayer:
        uri = f"{source.path!s}|layername={source.table}"
        return QgsVectorLayer(
            path=uri,
            baseName=layer_name,
            providerLib="ogr",
        )

    @profile_function("load style")
    def _load_layer_style(self, style_file: Path, layer: QgsMapLayer) -> None:
        if style_file.exists():
            LOGGER.info("Loading style from: %s", style_file)
            message, success = layer.loadNamedStyle(str(style_file))
            if not success:
                LOGGER.error("Loading style failed: %s", message)
        else:
            LOGGER.error("Style file not found: %s", style_file)

    @profile_function("set scale")
    def _set_layer_scale(self, layer: QgsMapLayer, scale: Scale) -> None:
        if scale.min is None and scale.max is None:
            return
        layer.setScaleBasedVisibility(True)
        layer.setMinimumScale(scale.min or 0)
        layer.setMaximumScale(scale.max or 0)

    def _indent(self, level: int) -> str:
        return level * 2 * NON_BREAK_SPACE

    def _advance_progress(self, feedback: QgsProcessingFeedback) -> None:
        self._added_map_layers += 1
        feedback.setProgress(self._progress())

    def _add_layer_tree_node(
        self,
        node: LayerTreeNode,
        parent_group: QgsLayerTreeGroup | QgsLayerTree,
        level: int,
        *,
        feedback: QgsProcessingFeedback,
    ) -> None:
        if feedback.isCanceled():
            return
        if isinstance(node, LayerGroup):
            self._add_group_node(node, parent_group, level, feedback=feedback)
        elif isinstance(node, EmbeddedLayerGroup):
            self._add_embedded_group_node(node, parent_group, level, feedback=feedback)
        elif isinstance(node, VectorLayer):
            self._add_vector_layer_node(node, parent_group, level, feedback=feedback)

    def _add_group_node(
        self,
        node: LayerGroup,
        parent_group: QgsLayerTreeGroup | QgsLayerTree,
        level: int,
        *,
        feedback: QgsProcessingFeedback,
    ) -> None:
        feedback.pushInfo(f"{self._indent(level)}{node.name}")
        group = parent_group.addGroup(node.name)
        if group is None:
            feedback.reportError(f"Cannot create group {node.name}")
            return
        group.setExpanded(False)
        for child in node.children:
            self._add_layer_tree_node(child, group, level + 1, feedback=feedback)

    def _add_embedded_group_node(
        self,
        node: EmbeddedLayerGroup,
        parent_group: QgsLayerTreeGroup | QgsLayerTree,
        level: int,
        *,
        feedback: QgsProcessingFeedback,
    ) -> None:
        feedback.pushInfo(
            f"{self._indent(level)}{node.name} - embedded group from {node.source}"
        )
        LOGGER.info("Embedding group %s from %s", node.name, node.source)
        embedded_group = self.project.createEmbeddedGroup(
            node.name,
            str(node.source),
            invisibleLayers=[],
        )
        if embedded_group is not None:
            parent_group.addChildNode(embedded_group)
            self._advance_progress(feedback)

    def _add_vector_layer_node(
        self,
        node: VectorLayer,
        parent_group: QgsLayerTreeGroup | QgsLayerTree,
        level: int,
        *,
        feedback: QgsProcessingFeedback,
    ) -> None:
        profiler.start(node.name)
        try:
            if isinstance(node.data_source, GpkgSource):
                layer = self._load_gpkg_layer(node.name, node.data_source)
            elif isinstance(node.data_source, PostgisSource):
                layer = self._load_postgis_layer(node.name, node.data_source)
            else:
                return

            if layer.isValid():
                feedback.pushInfo(f"{self._indent(level)}{node.name}")
            else:
                feedback.reportError(
                    f"{self._indent(level)}{node.name} - Invalid layer"
                )

            if node.style_file is not None:
                self._load_layer_style(style_file=node.style_file, layer=layer)
                if self.store_metadata:
                    layer.setCustomProperty(
                        LAYER_STYLE_FILE_PROPERTY, str(node.style_file)
                    )

            self._set_layer_scale(layer, node.scale)
            self._add_layer_to_map_themes(layer, node.map_theme_names)

            if self.project.addMapLayer(layer, addToLegend=False) is None:
                feedback.reportError("Adding layer to project failed")
                return

            profiled_add_layer = profile_function("add layer to the tree")(
                parent_group.addLayer
            )
            tree_layer = profiled_add_layer(layer)
            if tree_layer is not None:
                tree_layer.setExpanded(False)

            self._advance_progress(feedback)
        finally:
            profiler.end()

    @profile_function("Set themes")
    def _add_layer_to_map_themes(
        self, layer: QgsMapLayer, theme_names: MapThemeNames
    ) -> None:
        for theme_name in theme_names:
            self.layers_by_map_themes.setdefault(theme_name, []).append(layer)

    @profile_function("Load layers")
    def load_layers(self, feedback: QgsProcessingFeedback) -> None:
        """Load layers to the QGIS project."""
        root = self.project.layerTreeRoot()
        if root is None:
            feedback.reportError("cannot initialize layer tree")
            return

        feedback.pushInfo("Loading layers:")
        for node in self.config.layer_tree:
            self._add_layer_tree_node(node, root, level=0, feedback=feedback)

        self.map_theme_manager.add_themes(self.layers_by_map_themes)
