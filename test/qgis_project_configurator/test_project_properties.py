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

import pytest
from qgis.core import QgsCoordinateReferenceSystem, QgsProject

from qgis_project_configurator.models import (
    METADATA_SCOPE,
    CompiledConfig,
    ProjectCreationContext,
    ProjectEntry,
    ProjectProperties,
)
from qgis_project_configurator.project_properties import (
    read_creation_context,
    write_project_properties,
)


def _make_compiled_config(
    tmp_path: Path,
    *,
    project_properties: ProjectProperties | None = None,
    config_path: Path | None = None,
    data_source: str | Path = "gpkg",
    style_variant: str | None = "default",
) -> CompiledConfig:
    properties = (
        project_properties
        if project_properties is not None
        else [ProjectEntry(scope="scope", key="key", value="value")]
    )
    return CompiledConfig(
        layer_tree=[],
        project_properties=properties,
        layouts=[],
        metadata={},
        context=ProjectCreationContext(
            config_path=config_path or tmp_path.resolve() / "config.yaml",
            data_source=data_source,
            style_variant=style_variant,
        ),
    )


class TestWriteProjectProperties:
    def test_writes_entries_does_not_write_creation_metadata_by_default(
        self, tmp_path: Path
    ) -> None:
        project = QgsProject()
        compiled = _make_compiled_config(tmp_path)

        write_project_properties(project, compiled)

        assert project.readEntry("scope", "key", "") == ("value", True)
        assert project.readEntry(METADATA_SCOPE, "config_path", "") == ("", False)

    def test_writes_creation_metadata_when_requested(self, tmp_path: Path) -> None:
        config_path = tmp_path.resolve() / "config.yaml"
        project = QgsProject()
        compiled = _make_compiled_config(tmp_path, config_path=config_path)

        write_project_properties(project, compiled, store_metadata=True)

        assert project.readEntry("scope", "key", "") == ("value", True)
        assert project.readEntry(METADATA_SCOPE, "config_path", "") == (
            str(config_path),
            True,
        )
        assert project.readEntry(METADATA_SCOPE, "style_variant", "") == (
            "default",
            True,
        )
        assert project.readEntry(METADATA_SCOPE, "data_source", "") == ("gpkg", True)

    def test_stores_none_style_variant_as_empty_string(self, tmp_path: Path) -> None:
        project = QgsProject()
        compiled = _make_compiled_config(
            tmp_path, project_properties=[], style_variant=None
        )

        write_project_properties(project, compiled, store_metadata=True)

        assert project.readEntry(METADATA_SCOPE, "style_variant", "fallback") == (
            "",
            True,
        )

    def test_sets_project_crs_from_epsg_id(self, tmp_path: Path) -> None:
        project = QgsProject()
        compiled = _make_compiled_config(
            tmp_path,
            project_properties=[ProjectEntry(scope="crs", key="/", value=3067)],
        )

        write_project_properties(project, compiled)

        assert project.crs() == QgsCoordinateReferenceSystem.fromEpsgId(3067)
        assert project.readEntry("crs", "/", "") == ("", False)


class TestCreationMetadataRoundTrip:
    @pytest.mark.parametrize("style_variant", ["public", None])
    def test_round_trip_with_string_data_source(
        self,
        tmp_path: Path,
        style_variant: str | None,
    ) -> None:
        config_file = tmp_path.resolve() / "config.yaml"
        config_file.touch()

        project = QgsProject()
        compiled = _make_compiled_config(
            tmp_path,
            project_properties=[],
            config_path=config_file,
            data_source="db",
            style_variant=style_variant,
        )
        write_project_properties(project, compiled, store_metadata=True)

        assert read_creation_context(project) == ProjectCreationContext(
            config_path=config_file,
            data_source="db",
            style_variant=style_variant,
        )

    def test_round_trip_with_gpkg_path_data_source(self, tmp_path: Path) -> None:
        config_file = tmp_path.resolve() / "config.yaml"
        config_file.touch()
        gpkg_file = tmp_path.resolve() / "override.gpkg"
        gpkg_file.touch()

        project = QgsProject()
        compiled = _make_compiled_config(
            tmp_path,
            project_properties=[],
            config_path=config_file,
            data_source=gpkg_file,
            style_variant=None,
        )
        write_project_properties(project, compiled, store_metadata=True)

        result = read_creation_context(project)
        assert isinstance(result.data_source, Path)
        assert result == ProjectCreationContext(
            config_path=config_file,
            data_source=gpkg_file,
            style_variant=None,
        )

    def test_raises_when_metadata_missing(self) -> None:
        project = QgsProject()

        with pytest.raises(ValueError, match="missing required"):
            read_creation_context(project)

    def test_raises_when_config_file_deleted(self, tmp_path: Path) -> None:
        project = QgsProject()
        missing_config = tmp_path / "deleted.yaml"
        project.writeEntry(METADATA_SCOPE, "config_path", str(missing_config))
        project.writeEntry(METADATA_SCOPE, "data_source", "db")

        with pytest.raises(FileNotFoundError, match="does not exist"):
            read_creation_context(project)
