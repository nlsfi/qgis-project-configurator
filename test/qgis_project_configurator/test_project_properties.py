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
from unittest.mock import MagicMock, call

import pytest
from qgis.core import QgsCoordinateReferenceSystem, QgsProject

from qgis_project_configurator.models import (
    CompiledConfig,
    ProjectCreationContext,
    ProjectEntry,
    ProjectProperties,
)
from qgis_project_configurator.project_properties import (
    METADATA_SCOPE,
    ProjectManager,
    read_creation_context,
)


@pytest.fixture
def mock_project() -> MagicMock:
    return MagicMock()


@pytest.fixture
def make_project_manager(
    mock_project: MagicMock, tmp_path: Path
) -> Callable[..., ProjectManager]:
    """Create a ProjectManager with mock_project and defaults."""
    default_config_path = tmp_path.resolve() / "config.yaml"

    def _make(
        *,
        project: QgsProject | MagicMock = mock_project,
        project_properties: ProjectProperties | None = None,
        config_path: Path = default_config_path,
        data_source: str | Path = "gpkg",
        style_variant: str | None = "default",
    ) -> ProjectManager:
        properties = (
            project_properties
            if project_properties is not None
            else [ProjectEntry(scope="scope", key="key", value="value")]
        )
        compiled = CompiledConfig(
            layer_tree=[],
            project_properties=properties,
            layouts=[],
            metadata={},
            context=ProjectCreationContext(
                config_path=config_path,
                data_source=data_source,
                style_variant=style_variant,
            ),
        )
        return ProjectManager(project=project, compiled_config=compiled)

    return _make


class TestWriteProjectProperties:
    def test_writes_entries_without_metadata_by_default(
        self,
        make_project_manager: Callable[..., ProjectManager],
        mock_project: MagicMock,
    ) -> None:
        manager = make_project_manager()

        manager.write_project_properties()

        mock_project.writeEntry.assert_called_once_with(
            scope="scope", key="key", value="value"
        )

    def test_writes_creation_metadata_when_requested(
        self,
        make_project_manager: Callable[..., ProjectManager],
        mock_project: MagicMock,
        tmp_path: Path,
    ) -> None:
        config_path = tmp_path.resolve() / "config.yaml"
        manager = make_project_manager(config_path=config_path)

        manager.write_project_properties(store_metadata=True)

        assert mock_project.writeEntry.call_args_list == [
            call(scope="scope", key="key", value="value"),
            call(
                scope=METADATA_SCOPE,
                key="config_path",
                value=str(config_path),
            ),
            call(
                scope=METADATA_SCOPE,
                key="style_variant",
                value="default",
            ),
            call(
                scope=METADATA_SCOPE,
                key="data_source",
                value="gpkg",
            ),
        ]

    def test_stores_none_style_variant_as_empty_string(
        self,
        make_project_manager: Callable[..., ProjectManager],
        mock_project: MagicMock,
    ) -> None:
        manager = make_project_manager(project_properties=[], style_variant=None)

        manager.write_project_properties(store_metadata=True)

        mock_project.writeEntry.assert_any_call(
            scope=METADATA_SCOPE,
            key="style_variant",
            value="",
        )

    def test_sets_project_crs_from_epsg_id(
        self,
        make_project_manager: Callable[..., ProjectManager],
        mock_project: MagicMock,
    ) -> None:
        manager = make_project_manager(
            project_properties=[ProjectEntry(scope="crs", key="/", value=3067)]
        )

        manager.write_project_properties()

        mock_project.setCrs.assert_called_once_with(
            QgsCoordinateReferenceSystem.fromEpsgId(3067)
        )
        mock_project.writeEntry.assert_not_called()


class TestCreationMetadataRoundTrip:
    @pytest.mark.parametrize("style_variant", ["public", None])
    def test_round_trip_with_string_data_source(
        self,
        make_project_manager: Callable[..., ProjectManager],
        tmp_path: Path,
        style_variant: str | None,
    ) -> None:
        config_file = tmp_path.resolve() / "config.yaml"
        config_file.touch()

        project = QgsProject()
        manager = make_project_manager(
            project=project,
            project_properties=[],
            config_path=config_file,
            data_source="db",
            style_variant=style_variant,
        )
        manager.write_project_properties(store_metadata=True)

        assert read_creation_context(project) == ProjectCreationContext(
            config_path=config_file,
            data_source="db",
            style_variant=style_variant,
        )

    def test_round_trip_with_gpkg_path_data_source(
        self,
        make_project_manager: Callable[..., ProjectManager],
        tmp_path: Path,
    ) -> None:
        config_file = tmp_path.resolve() / "config.yaml"
        config_file.touch()
        gpkg_file = tmp_path.resolve() / "override.gpkg"
        gpkg_file.touch()

        project = QgsProject()
        manager = make_project_manager(
            project=project,
            project_properties=[],
            config_path=config_file,
            data_source=gpkg_file,
            style_variant=None,
        )
        manager.write_project_properties(store_metadata=True)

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
