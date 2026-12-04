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

from dataclasses import asdict
from pathlib import Path

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsProcessingFeedback,
    QgsProject,
)

from qgis_project_configurator.models import (
    METADATA_SCOPE,
    CompiledConfig,
    ProjectCreationContext,
    ProjectEntry,
)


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


def write_project_properties(
    project: QgsProject,
    compiled_config: CompiledConfig,
    *,
    store_metadata: bool = False,
    feedback: QgsProcessingFeedback | None = None,
) -> None:
    """Write project properties and optional creation metadata to a QGIS project."""
    feedback = QgsProcessingFeedback() if feedback is None else feedback

    for entry in compiled_config.project_properties:
        # CRS is a special case. Refactor if these become common.
        if entry.scope == "crs":
            _set_project_crs(project, entry.value, feedback)
        else:
            _write_project_entry(project, entry, feedback)

    if store_metadata:
        _write_creation_metadata(project, compiled_config.context, feedback)


def _write_project_entry(
    project: QgsProject,
    entry: ProjectEntry,
    feedback: QgsProcessingFeedback,
) -> None:
    feedback.pushDebugInfo(f"Writing project entry: {asdict(entry)}")
    project.writeEntry(scope=entry.scope, key=entry.key, value=entry.value)


def _set_project_crs(
    project: QgsProject,
    crs: int,
    feedback: QgsProcessingFeedback,
) -> None:
    feedback.pushInfo(f"Setting project CRS to EPSG:{crs}")
    project.setCrs(QgsCoordinateReferenceSystem.fromEpsgId(crs))


def _write_creation_metadata(
    project: QgsProject,
    context: ProjectCreationContext,
    feedback: QgsProcessingFeedback,
) -> None:
    feedback.pushDebugInfo("Writing project creation metadata into project")
    data_source = (
        str(context.data_source.resolve())
        if isinstance(context.data_source, Path)
        else context.data_source
    )
    metadata_entries = (
        ProjectEntry(
            scope=METADATA_SCOPE,
            key="config_path",
            value=str(context.config_path.resolve()),
        ),
        ProjectEntry(
            scope=METADATA_SCOPE,
            key="style_variant",
            value=context.style_variant or "",
        ),
        ProjectEntry(
            scope=METADATA_SCOPE,
            key="data_source",
            value=data_source,
        ),
    )
    for entry in metadata_entries:
        _write_project_entry(project, entry, feedback)
