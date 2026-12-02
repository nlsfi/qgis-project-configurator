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
from dataclasses import asdict
from pathlib import Path

from qgis.core import QgsCoordinateReferenceSystem, QgsProject

from qgis_project_configurator.models import (
    CompiledConfig,
    ProjectCreationContext,
    ProjectEntry,
)

LOGGER = logging.getLogger(__name__)
METADATA_SCOPE = "qgis_project_configurator"


def read_creation_context(project: QgsProject) -> ProjectCreationContext:
    """Read project creation metadata stored in a QGIS project."""
    config_str, ok_config = project.readEntry(METADATA_SCOPE, "config_path", "")
    data_source_str, ok_data_source = project.readEntry(
        METADATA_SCOPE, "data_source", ""
    )
    style_variant_str, _ = project.readEntry(METADATA_SCOPE, "style_variant", "")

    if not (ok_config and config_str and ok_data_source and data_source_str):
        msg = "Project is missing required qgis_project_configurator metadata."
        raise ValueError(msg)

    config_path = Path(config_str)
    if not config_path.is_file():
        msg = f"Configured YAML file does not exist: {config_path}"
        raise FileNotFoundError(msg)

    data_source_path = Path(data_source_str)
    data_source: str | Path = (
        data_source_path if data_source_path.is_file() else data_source_str
    )

    return ProjectCreationContext(
        config_path=config_path,
        data_source=data_source,
        style_variant=style_variant_str or None,
    )


class ProjectManager:
    """Manage project properties."""

    def __init__(
        self,
        project: QgsProject,
        compiled_config: CompiledConfig,
    ) -> None:
        self.project = project
        self.project_properties = compiled_config.project_properties
        self.context = compiled_config.context

    def _write_project_entry(self, entry: ProjectEntry) -> None:
        LOGGER.info("Writing project entry: %s", asdict(entry))
        self.project.writeEntry(scope=entry.scope, key=entry.key, value=entry.value)

    def write_project_properties(self, *, store_metadata: bool = False) -> None:
        """Write project properties to the created QGIS project."""
        for entry in self.project_properties:
            # Crs is a special case. Refactor if these become common.
            if entry.scope == "crs":
                self._handle_project_crs(entry.value)
            else:
                self._write_project_entry(entry)
        if store_metadata:
            self._write_project_creation_metadata()

    def _handle_project_crs(self, crs: int) -> None:
        LOGGER.info("Setting project crs to: epsg %s", crs)
        self.project.setCrs(QgsCoordinateReferenceSystem.fromEpsgId(crs))

    def _write_project_creation_metadata(self) -> None:
        LOGGER.info("writing project creation metadata into project")
        self._write_project_entry(
            ProjectEntry(
                scope="qgis_project_configurator",
                key="config_path",
                value=str(self.context.config_path.resolve()),
            )
        )
        self._write_project_entry(
            ProjectEntry(
                scope="qgis_project_configurator",
                key="style_variant",
                value=self.context.style_variant or "",
            )
        )
        data_source = (
            str(self.context.data_source.resolve())
            if isinstance(self.context.data_source, Path)
            else self.context.data_source
        )
        self._write_project_entry(
            ProjectEntry(
                scope="qgis_project_configurator", key="data_source", value=data_source
            )
        )
