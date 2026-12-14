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

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from typing import Any

from qgis.core import QgsMapLayer

METADATA_SCOPE = "qgis_project_configurator"
LAYER_STYLE_FILE_PROPERTY = f"{METADATA_SCOPE}/style_file"


@dataclass(frozen=True)
class PostgisSource:
    """Represent a PostGIS layer data source."""

    type: str
    service: str
    schema: str
    geom_column: str
    table: str


@dataclass(frozen=True)
class GpkgSource:
    """Represent a GeoPackage layer data source."""

    type: str
    path: Path
    table: str


DataSource = PostgisSource | GpkgSource


@dataclass(frozen=True)
class Scale:
    """Define minimum and maximum visibility scale thresholds."""

    min: int | float | None
    max: int | float | None


MapThemeNames = Sequence[str]


MapThemes = Mapping[str, Sequence[QgsMapLayer]]


@dataclass(frozen=True)
class VectorLayer:
    """Represent a configured vector layer in the layer tree."""

    name: str
    style_file: Path | None
    data_source: DataSource
    scale: Scale
    map_theme_names: MapThemeNames


@dataclass(frozen=True)
class LayerGroup:
    """Represent a group containing child layer tree nodes."""

    name: str
    children: Sequence["LayerTreeNode"]


@dataclass(frozen=True)
class EmbeddedLayerGroup:
    """Represent a layer group embedded from an external project file."""

    name: str
    source: Path


LayerTreeNode = VectorLayer | LayerGroup | EmbeddedLayerGroup


LayerTree = Sequence[LayerTreeNode]


@dataclass(frozen=True)
class ProjectEntry:
    """Represent a key-value entry in QGIS project properties."""

    scope: str
    key: str
    value: Any


ProjectProperties = Sequence[ProjectEntry]


@dataclass(frozen=True)
class PrintLayout:
    """Represent a print layout configuration."""

    layout_file: Path
    atlas_coverage_layer_name: str | None


PrintLayouts = Sequence[PrintLayout]


Metadata = Mapping[str, Any]


@dataclass(frozen=True)
class ProjectCreationContext:
    """Inputs used to compile the configuration."""

    config_path: Path
    data_source: str | Path
    style_variant: str | None


@dataclass(frozen=True)
class CompiledConfig:
    """Represent the complete compiled configuration for a QGIS project."""

    layer_tree: LayerTree
    project_properties: ProjectProperties
    layouts: PrintLayouts
    metadata: Metadata
    context: ProjectCreationContext

    def count_map_layers(self) -> int:
        """Count the total number of layers and embedded groups in the layer tree."""

        def count(node: LayerTreeNode) -> int:
            if isinstance(node, LayerGroup):
                return sum(count(child_node) for child_node in node.children)
            if isinstance(node, (VectorLayer, EmbeddedLayerGroup)):
                return 1
            return 0

        return sum(count(node) for node in self.layer_tree)


class ConfigStyle(Enum):
    """Syntax style for layer syntax in a configuration template."""

    DEFAULT = auto()
    COMPACT_LAYERS = auto()


StyleCategoryFlags = QgsMapLayer.StyleCategory | int

DEFAULT_STYLE_CATEGORIES = (
    QgsMapLayer.StyleCategory.Symbology | QgsMapLayer.StyleCategory.Labeling
)


@dataclass(frozen=True)
class StyleExportResult:
    """Outcome of a layer style export."""

    exported_layers: list[str]
    failed_layers: dict[str, str]  # layer_name -> error reason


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
    style_folder: Path | None = None
    config_style: ConfigStyle = ConfigStyle.DEFAULT
    styles: Sequence[StyleExportTarget] = ()
    style_categories: StyleCategoryFlags = DEFAULT_STYLE_CATEGORIES

    @property
    def planned_files(self) -> list[Path]:
        """All file paths that writing this plan would create."""
        return [self.output_file, *(style.output_path for style in self.styles)]
