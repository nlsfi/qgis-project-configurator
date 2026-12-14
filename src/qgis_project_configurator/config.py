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
from copy import deepcopy
from pathlib import Path
from typing import Any, Literal

from qgis_project_configurator.models import (
    CompiledConfig,
    DataSource,
    EmbeddedLayerGroup,
    GpkgSource,
    LayerGroup,
    LayerTree,
    MapThemeNames,
    PostgisSource,
    PrintLayout,
    PrintLayouts,
    ProjectCreationContext,
    ProjectEntry,
    ProjectProperties,
    Scale,
    VectorLayer,
)
from qgis_project_configurator.yaml_utils import load_config

LOGGER = logging.getLogger(__name__)


def compile_config(
    config_path: Path,
    data_source: str | Path,
    *,
    style_variant: str | None = None,
    project_dir: Path | None = None,
) -> CompiledConfig:
    """Load and compile a YAML project configuration."""
    raw_config = load_config(config_path)
    # TODO: add explicit config parsing / validation step
    return ConfigCompiler(
        raw_config=raw_config,
        config_path=config_path,
        data_source=data_source,
        style_variant=style_variant,
        project_dir=project_dir,
    ).compile()


def _merge_dicts(defaults: dict, override: dict) -> dict:
    """Merge two dicts, override wins."""
    merged = deepcopy(defaults)
    for key, value in override.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
            merged[key] = _merge_dicts(merged[key], value)
        else:
            merged[key] = deepcopy(value)
    return merged


class ConfigCompiler:
    """Compile parsed configuration dict into unambiguous dataclasses."""

    def __init__(
        self,
        raw_config: dict,
        config_path: Path,
        data_source: str | Path,
        style_variant: str | None = None,
        *,
        project_dir: Path | None = None,
    ) -> None:
        self.raw_config = raw_config
        self.config_path = config_path.resolve()
        self.config_dir = self.config_path.parent
        self.data_source = data_source
        self.style_variant = style_variant
        self.project_dir = project_dir.resolve() if project_dir else None

    def compile(self) -> CompiledConfig:
        """Compile the config."""
        return CompiledConfig(
            layer_tree=self._compile_layer_tree(self.raw_config.get("layer_tree", [])),
            project_properties=self._compile_project_properties(
                self.raw_config.get("project_properties", {})
            ),
            layouts=self._compile_layouts(self.raw_config.get("layouts", [])),
            metadata=self.raw_config.get("metadata") or {},  # TODO: Metadata structure
            context=ProjectCreationContext(
                config_path=self.config_path,
                data_source=self.data_source,
                style_variant=self.style_variant,
            ),
        )

    def _compile_layer_tree(
        self, tree: list, parent_defaults: dict | None = None
    ) -> LayerTree:
        compiled: list = []
        parent_defaults = parent_defaults or {}
        base_data_sources = self.raw_config.get("data_sources", {})

        for node in tree:
            node_defaults = node.get("defaults", {})
            node_defaults = _merge_dicts(
                defaults=parent_defaults, override=node_defaults
            )
            node_defaults["data_source_overrides"] = _merge_dicts(
                defaults=base_data_sources,
                override=node_defaults.get("data_source_overrides", {}),
            )
            if "group" in node:
                sub_tree = node.get("children", [])
                compiled_group = LayerGroup(
                    name=node["group"],
                    children=self._compile_layer_tree(sub_tree, node_defaults),
                )
                if len(compiled_group.children) > 0:
                    compiled.append(compiled_group)
            elif "vector_layer" in node:
                layer_config = _merge_dicts(defaults=node_defaults, override=node)
                compiled_layer = self._compile_vector_layer(layer_config)
                if compiled_layer:
                    compiled.append(compiled_layer)
            elif "embedded_group" in node:
                compiled.append(
                    EmbeddedLayerGroup(
                        name=node["embedded_group"],
                        source=self._resolve_relative_path(
                            node["source"], relative_to=self.project_dir
                        ),
                    )
                )
        return compiled

    def _compile_vector_layer(self, layer_config: dict) -> VectorLayer | None:
        layer_name: str | None = layer_config.get("vector_layer")
        if layer_name is None:
            LOGGER.error("no layer name specified")
            return None
        style: str | None = layer_config.get("style")
        style_overrides: dict | None = layer_config.get("style_overrides")
        scale: dict | None = layer_config.get("scale")
        data_source_overrides: dict | None = layer_config.get("data_source_overrides")
        table: str | None = layer_config.get("table")
        map_themes: list | None = layer_config.get("map_themes")

        compiled_style_file = self._compile_style_file(style, style_overrides)
        if compiled_style_file == "exclude":
            LOGGER.info("Layer %s excluded", layer_name)
            return None
        compiled_data_source = self._compile_data_source(table, data_source_overrides)
        if not compiled_data_source:
            LOGGER.warning("Data source not defined for layer %s, excluded", layer_name)
            return None
        compiled_scale = self._compile_scale(scale)
        compiled_map_themes = self._compile_map_themes(map_themes)

        return VectorLayer(
            name=layer_name,
            style_file=compiled_style_file,
            data_source=compiled_data_source,
            scale=compiled_scale,
            map_theme_names=compiled_map_themes,
        )

    def _compile_style_file(
        self, style: str | None, style_overrides: dict | None
    ) -> Literal["exclude"] | Path | None:
        style_file = None
        if style_overrides and self.style_variant:
            style_file = style_overrides.get(self.style_variant) or style
        elif style:
            style_file = style
        if style_file is None or style_file == "exclude":
            return style_file
        return self._resolve_relative_path(style_file)

    def _compile_data_source(
        self, table: str | None, data_source_overrides: dict | None
    ) -> DataSource | None:
        def construct_source_dict() -> dict | None:
            # TODO: refactor source-dict creation
            source_dict = None
            # geopackage override
            if isinstance(self.data_source, Path) and table:
                source_dict = {
                    "type": "gpkg",
                    # resolve path as is
                    "path": self.data_source.resolve(),
                    "table": table,
                }
            # multiple data sources configured for layer (or layer group defaults)
            elif data_source_overrides and self.data_source in data_source_overrides:
                source_dict = data_source_overrides[self.data_source].copy()
                # use table key only if source specific config does not define it
                if table and source_dict.get("table") is None:
                    source_dict["table"] = table
            # only table specified
            # TODO: this branch should never run: we always merge data_sources
            # to data_source_overrides
            elif isinstance(self.data_source, str) and table:
                source_dict = self.raw_config["data_sources"][self.data_source].copy()
                source_dict["table"] = table
            # finally apply relative path in case of gpkg file path defined in config
            if (
                source_dict
                and isinstance(self.data_source, str)
                and source_dict["type"] == "gpkg"
            ):
                source_dict["path"] = self._resolve_relative_path(source_dict["path"])  # type: ignore [arg-type, valid-type]
            return source_dict

        def map_source_dict_to_class(source_dict: dict) -> DataSource:
            if source_dict["type"] == "gpkg":
                return GpkgSource(
                    type="gpkg",
                    path=source_dict["path"],
                    table=source_dict["table"],
                )
            return PostgisSource(
                type=source_dict["type"],
                service=source_dict["service"],
                schema=source_dict["schema"],
                geom_column=source_dict["geom_column"],
                table=source_dict["table"],
            )

        source_dict = construct_source_dict()
        if not source_dict:
            return None

        return map_source_dict_to_class(source_dict)

    def _compile_scale(self, scale: dict | None) -> Scale:
        scale = scale or {}
        return Scale(
            min=scale.get("min"),
            max=scale.get("max"),
        )

    def _compile_map_themes(self, map_themes: list | None) -> MapThemeNames:
        return map_themes or []

    def _compile_project_properties(
        self, raw_properties: dict, entry_path: list[str] | None = None
    ) -> ProjectProperties:
        """Transform project properties dict to a flat list of ProjectEntries."""
        compiled_properties: list[ProjectEntry] = []
        entry_path = entry_path or []
        for key, value in raw_properties.items():
            # Store the path of each project entry. This means mapping the dict
            # hierarchy to the path-like keys expected by QgsProject.writeEntry()
            current_entry_path = [*entry_path, key]
            if isinstance(value, dict):
                # Recurse to allow for arbitrary nesting of keys in config
                compiled_properties.extend(
                    self._compile_project_properties(value, current_entry_path)
                )
            else:
                # Construct a project entry
                compiled_properties.append(
                    ProjectEntry(
                        # Map the first key to scope
                        scope=current_entry_path[0],
                        # Construct the path-like key from the rest, or use
                        # scope root ("/")
                        key="/".join(current_entry_path[1:]) or "/",
                        value=self._normalize_property_value(key, value),
                    )
                )
        return compiled_properties

    def _normalize_property_value(self, key: str, value: Any) -> Any:  # noqa: ANN401
        """Apply QGIS-specific formatting to property values."""
        match key:
            case "WMSCrsList":
                return [f"EPSG:{crs}" if isinstance(crs, int) else crs for crs in value]
            case "WMSExtent":
                return [str(coordinate) for coordinate in value]
            case _:
                return value

    def _compile_layouts(self, raw_layouts: list[dict]) -> PrintLayouts:
        return [
            PrintLayout(
                layout_file=self._resolve_relative_path(layout["layout_file"]),
                atlas_coverage_layer_name=layout.get("atlas_coverage_layer"),
            )
            for layout in raw_layouts
        ]

    def _resolve_relative_path(
        self, path: Path | str, relative_to: Path | None = None
    ) -> Path:
        """Resolve path, by default relative to the config dir."""
        base_dir = relative_to or self.config_dir
        return (base_dir / path).resolve()
