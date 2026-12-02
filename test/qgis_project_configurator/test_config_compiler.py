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

from collections.abc import Callable
from pathlib import Path

import pytest

from qgis_project_configurator.config_compiler import ConfigCompiler
from qgis_project_configurator.models import (
    CompiledConfig,
    EmbeddedLayerGroup,
    GpkgSource,
    LayerGroup,
    PostgisSource,
    PrintLayout,
    ProjectCreationContext,
    ProjectEntry,
    Scale,
    VectorLayer,
)


@pytest.fixture
def compile_test_config(
    base_config: dict, tmp_path: Path
) -> Callable[..., CompiledConfig]:
    """Compile base_config (or a mutated copy) with defaults."""
    resolved_tmp = tmp_path.resolve()
    default_config_path = resolved_tmp / "config.yaml"

    def _compile(
        raw_config: dict | None = None,
        *,
        config_path: Path = default_config_path,
        data_source: str | Path = "db",
        style_variant: str | None = None,
        project_dir: Path | None = None,
    ) -> CompiledConfig:
        return ConfigCompiler(
            raw_config=raw_config if raw_config is not None else base_config,
            config_path=config_path,
            data_source=data_source,
            style_variant=style_variant,
            project_dir=project_dir,
        ).compile()

    return _compile


class TestStyleResolution:
    @pytest.mark.parametrize(
        ("style_variant", "expected_filename"),
        [
            (None, "style.qml"),
            ("this-has-no-style", "style.qml"),
            ("public", "green.qml"),
        ],
    )
    def test_layer_style_resolution(
        self,
        base_config: dict,
        tmp_path: Path,
        compile_test_config: Callable[..., CompiledConfig],
        style_variant: str | None,
        expected_filename: str,
    ) -> None:
        base_config["layer_tree"] = [
            {
                "vector_layer": "layer",
                "style": "./style.qml",
                "style_overrides": {"public": "./green.qml", "secret": "exclude"},
                "table": "table",
            },
        ]
        compiled = compile_test_config(style_variant=style_variant)

        assert isinstance(compiled.layer_tree[0], VectorLayer)
        assert (
            compiled.layer_tree[0].style_file == tmp_path.resolve() / expected_filename
        )

    def test_exclude_layer_excluded(
        self,
        base_config: dict,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["layer_tree"] = [
            {
                "vector_layer": "layer",
                "style": "./style.qml",
                "style_overrides": {"public": "./green.qml", "secret": "exclude"},
                "table": "table",
            },
            {
                "vector_layer": "layer2",
                "style": "./style2.qml",
                "style_overrides": {"public": "./green.qml", "secret": "./red.qml"},
                "table": "table2",
            },
        ]
        compiled = compile_test_config(style_variant="secret")

        assert len(compiled.layer_tree) == 1
        assert compiled.layer_tree[0].name == "layer2"


class TestDataSources:
    def test_layer_postgis_source_constructed_from_table(
        self,
        base_config: dict,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["data_sources"] = {
            "db": {
                "type": "postgis",
                "service": "db",
                "schema": "public",
                "geom_column": "geom",
            },
        }
        base_config["layer_tree"] = [{"vector_layer": "layer", "table": "table"}]

        compiled = compile_test_config(data_source="db")

        assert isinstance(compiled.layer_tree[0], VectorLayer)
        assert compiled.layer_tree[0].data_source == PostgisSource(
            type="postgis",
            service="db",
            schema="public",
            geom_column="geom",
            table="table",
        )

    def test_layer_gpkg_source_constructed_from_table(
        self,
        base_config: dict,
        tmp_path: Path,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["data_sources"] = {
            "gpkg": {"type": "gpkg", "path": "./data.gpkg"},
        }
        base_config["layer_tree"] = [{"vector_layer": "layer", "table": "table"}]

        compiled = compile_test_config(data_source="gpkg")

        assert isinstance(compiled.layer_tree[0], VectorLayer)
        assert compiled.layer_tree[0].data_source == GpkgSource(
            type="gpkg",
            path=tmp_path.resolve() / "data.gpkg",
            table="table",
        )

    def test_geopackage_override_path_resolved(
        self,
        base_config: dict,
        tmp_path: Path,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["layer_tree"] = [{"vector_layer": "layer", "table": "table"}]
        gpkg_path = tmp_path.resolve() / "data.gpkg"

        compiled = compile_test_config(data_source=gpkg_path)

        assert isinstance(compiled.layer_tree[0], VectorLayer)
        assert compiled.layer_tree[0].data_source == GpkgSource(
            type="gpkg", path=gpkg_path, table="table"
        )

    def test_layer_source_specific_config_overrides_table(
        self,
        base_config: dict,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["layer_tree"] = [
            {
                "vector_layer": "layer",
                "table": "table_1",
                "data_source_overrides": {
                    "db": {
                        "type": "postgis",
                        "service": "db",
                        "schema": "public",
                        "geom_column": "geometry",
                        "table": "table_2",
                    }
                },
            },
        ]
        compiled = compile_test_config()

        assert isinstance(compiled.layer_tree[0], VectorLayer)
        assert compiled.layer_tree[0].data_source.table == "table_2"

    def test_layer_source_specific_config_overrides_default_data_sources(
        self,
        base_config: dict,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["data_sources"] = {
            "db": {
                "type": "postgis",
                "service": "service",
                "schema": "public",
                "geom_column": "geometry",
            },
        }
        base_config["layer_tree"] = [
            {
                "vector_layer": "layer",
                "table": "table_1",
                "data_source_overrides": {
                    "db": {
                        "type": "postgis",
                        "service": "service_2",
                        "schema": "secret",
                        "geom_column": "geom",
                        "table": "table_2",
                    }
                },
            },
        ]
        compiled = compile_test_config()

        assert isinstance(compiled.layer_tree[0], VectorLayer)
        assert compiled.layer_tree[0].data_source == PostgisSource(
            type="postgis",
            service="service_2",
            schema="secret",
            geom_column="geom",
            table="table_2",
        )

    def test_layer_data_source_overrides_merges_with_global_data_sources(
        self,
        base_config: dict,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["data_sources"] = {
            "db": {
                "type": "postgis",
                "service": "service",
                "schema": "public",
                "geom_column": "geometry",
                "table": None,
            }
        }
        base_config["layer_tree"] = [
            {
                "vector_layer": "layer",
                "table": "table",
                "data_source_overrides": {"db": {"table": "layer_table"}},
            },
        ]
        compiled = compile_test_config()

        assert isinstance(compiled.layer_tree[0], VectorLayer)
        assert compiled.layer_tree[0].data_source == PostgisSource(
            type="postgis",
            service="service",
            schema="public",
            geom_column="geometry",
            table="layer_table",
        )


class TestGroupDefaultsAndMerging:
    def test_group_default_scale_applies_to_layer(
        self,
        base_config: dict,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["layer_tree"] = [
            {
                "group": "all",
                "defaults": {"scale": {"min": 10}},
                "children": [{"vector_layer": "layer", "table": "table"}],
            }
        ]
        compiled = compile_test_config()

        assert isinstance(compiled.layer_tree[0], LayerGroup)
        assert isinstance(compiled.layer_tree[0].children[0], VectorLayer)
        assert compiled.layer_tree[0].children[0].scale == Scale(min=10, max=None)

    def test_group_default_sources_apply_to_layer(
        self,
        base_config: dict,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["data_sources"] = {
            "db": {
                "type": "postgis",
                "service": "service",
                "schema": "public",
                "geom_column": "geometry",
                "table": None,
            },
        }
        base_config["layer_tree"] = [
            {
                "group": "all",
                "defaults": {
                    "data_source_overrides": {
                        "db": {
                            "type": "postgis",
                            "service": "group_service",
                            "schema": "group_schema",
                            "geom_column": "group_geometry",
                        }
                    }
                },
                "children": [{"vector_layer": "layer", "table": "layer_table"}],
            }
        ]
        compiled = compile_test_config()

        assert isinstance(compiled.layer_tree[0], LayerGroup)
        assert isinstance(compiled.layer_tree[0].children[0], VectorLayer)
        assert compiled.layer_tree[0].children[0].data_source == PostgisSource(
            type="postgis",
            service="group_service",
            schema="group_schema",
            geom_column="group_geometry",
            table="layer_table",
        )

    def test_layer_map_themes(
        self,
        base_config: dict,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["layer_tree"] = [
            {"vector_layer": "layer", "table": "table", "map_themes": ["all", "index"]}
        ]
        compiled = compile_test_config()

        assert isinstance(compiled.layer_tree[0], VectorLayer)
        assert compiled.layer_tree[0].map_theme_names == ["all", "index"]

    def test_group_default_map_themes_apply_to_layer(
        self,
        base_config: dict,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["layer_tree"] = [
            {
                "group": "all",
                "defaults": {"map_themes": ["all"]},
                "children": [{"vector_layer": "layer", "table": "layer_table"}],
            }
        ]
        compiled = compile_test_config()

        assert isinstance(compiled.layer_tree[0], LayerGroup)
        assert isinstance(compiled.layer_tree[0].children[0], VectorLayer)
        assert compiled.layer_tree[0].children[0].map_theme_names == ["all"]

    def test_merged_group_defaults_apply_to_layer(
        self,
        base_config: dict,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["layer_tree"] = [
            {
                "group": "all",
                "defaults": {
                    "map_themes": ["all"],
                    "data_source_overrides": {
                        "db": {
                            "type": "postgis",
                            "service": "another_service",
                            "schema": "public",
                            "geom_column": "geometry",
                        }
                    },
                },
                "children": [
                    {
                        "group": "group_10k",
                        "defaults": {
                            "scale": {"min": 10000},
                            "map_themes": ["all", "10k"],
                            "data_source_overrides": {"db": {"schema": "secret"}},
                        },
                        "children": [{"vector_layer": "layer", "table": "table"}],
                    },
                ],
            }
        ]
        compiled = compile_test_config()

        assert isinstance(compiled.layer_tree[0], LayerGroup)
        assert isinstance(compiled.layer_tree[0].children[0], LayerGroup)
        assert compiled.layer_tree[0].children[0].children[0] == VectorLayer(
            name="layer",
            data_source=PostgisSource(
                type="postgis",
                service="another_service",
                schema="secret",
                geom_column="geometry",
                table="table",
            ),
            scale=Scale(min=10000, max=None),
            map_theme_names=["all", "10k"],
            style_file=None,
        )

    def test_nested_data_source_overrides_merge_with_global_data_sources(
        self,
        base_config: dict,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["data_sources"] = {
            "db": {
                "type": "postgis",
                "service": "service",
                "schema": "public",
                "geom_column": "geometry",
                "table": None,
            }
        }
        base_config["layer_tree"] = [
            {
                "group": "all",
                "defaults": {
                    "data_source_overrides": {
                        "db": {"service": "group_service", "geom_column": "geom"}
                    },
                },
                "children": [
                    {
                        "group": "group_10k",
                        "defaults": {
                            "data_source_overrides": {
                                "db": {"schema": "secret", "service": "10k"}
                            },
                        },
                        "children": [
                            {
                                "vector_layer": "layer",
                                "table": "table",
                                "data_source_overrides": {
                                    "db": {"table": "layer_table"}
                                },
                            },
                        ],
                    },
                ],
            }
        ]
        compiled = compile_test_config()

        assert isinstance(compiled.layer_tree[0], LayerGroup)
        assert isinstance(compiled.layer_tree[0].children[0], LayerGroup)
        assert isinstance(compiled.layer_tree[0].children[0].children[0], VectorLayer)
        assert compiled.layer_tree[0].children[0].children[
            0
        ].data_source == PostgisSource(
            type="postgis",
            service="10k",
            schema="secret",
            geom_column="geom",
            table="layer_table",
        )


class TestEmbeddedGroups:
    def test_embedded_group_project_path_resolved_with_project_dir(
        self,
        base_config: dict,
        tmp_path: Path,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["layer_tree"] = [
            {"embedded_group": "group", "source": "./project.qgs"},
        ]
        project_dir = tmp_path.resolve() / "project_dir"

        compiled = compile_test_config(project_dir=project_dir)

        assert isinstance(compiled.layer_tree[0], EmbeddedLayerGroup)
        assert compiled.layer_tree[0].source == project_dir / "project.qgs"

    def test_embedded_group_falls_back_to_config_dir_without_project_dir(
        self,
        base_config: dict,
        tmp_path: Path,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["layer_tree"] = [
            {"embedded_group": "group", "source": "./project.qgs"},
        ]

        compiled = compile_test_config(project_dir=None)

        assert isinstance(compiled.layer_tree[0], EmbeddedLayerGroup)
        assert compiled.layer_tree[0].source == tmp_path.resolve() / "project.qgs"


class TestProjectProperties:
    def test_flat_project_properties_mapped_to_entries(
        self,
        base_config: dict,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["project_properties"] = {
            "property_1": "value",
            "property_2": 2,
        }

        compiled = compile_test_config()

        assert compiled.project_properties == [
            ProjectEntry(scope="property_1", key="/", value="value"),
            ProjectEntry(scope="property_2", key="/", value=2),
        ]

    def test_nested_project_properties_mapped_to_entries(
        self,
        base_config: dict,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["project_properties"] = {
            "property_1": {
                "key_1": {
                    "nested_key": "nested_value",
                    "nested_key_2": True,
                },
                "key_2": ["value", 2],
            },
            "property_2": 2,
        }

        compiled = compile_test_config()

        assert compiled.project_properties == [
            ProjectEntry(
                scope="property_1", key="key_1/nested_key", value="nested_value"
            ),
            ProjectEntry(scope="property_1", key="key_1/nested_key_2", value=True),
            ProjectEntry(scope="property_1", key="key_2", value=["value", 2]),
            ProjectEntry(scope="property_2", key="/", value=2),
        ]

    def test_properties_normalized(
        self,
        base_config: dict,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["project_properties"] = {
            "WMSCrsList": [3067, 4236, "EPSG:5048"],
            "WMSExtent": [1, 2, "3", 4],
        }

        compiled = compile_test_config()

        assert compiled.project_properties == [
            ProjectEntry(
                scope="WMSCrsList",
                key="/",
                value=["EPSG:3067", "EPSG:4236", "EPSG:5048"],
            ),
            ProjectEntry(scope="WMSExtent", key="/", value=["1", "2", "3", "4"]),
        ]


class TestLayouts:
    def test_layouts_compiled_and_paths_resolved(
        self,
        base_config: dict,
        tmp_path: Path,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        base_config["layouts"] = [
            {"layout_file": "./atlas.qpt", "atlas_coverage_layer": "countries"},
            {"layout_file": "./overview.qpt"},
        ]

        compiled = compile_test_config()

        assert compiled.layouts == [
            PrintLayout(
                layout_file=tmp_path.resolve() / "atlas.qpt",
                atlas_coverage_layer_name="countries",
            ),
            PrintLayout(
                layout_file=tmp_path.resolve() / "overview.qpt",
                atlas_coverage_layer_name=None,
            ),
        ]


class TestProjectCreationContext:
    def test_compiled_config_stores_creation_context(
        self,
        tmp_path: Path,
        compile_test_config: Callable[..., CompiledConfig],
    ) -> None:
        config_path = tmp_path.resolve() / "my_config.yaml"
        compiled = compile_test_config(
            config_path=config_path,
            data_source="db",
            style_variant="public",
        )

        assert compiled.context == ProjectCreationContext(
            config_path=config_path,
            data_source="db",
            style_variant="public",
        )
