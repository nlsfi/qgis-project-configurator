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

from qgis.core import QgsProcessingFeedback, QgsProject

from qgis_project_configurator.config_compiler import ConfigCompiler
from qgis_project_configurator.layer_manager import LayerManager
from qgis_project_configurator.layout_manager import LayoutManager
from qgis_project_configurator.map_theme_manager import MapThemeManager
from qgis_project_configurator.models import CompiledConfig
from qgis_project_configurator.project_manager import ProjectManager
from qgis_project_configurator.runtime_profiler import profiler
from qgis_project_configurator.yaml_loader import load_config

LOGGER = logging.getLogger(__name__)


def compile_config(
    config_path: Path,
    data_source: str | Path,
    style_variant: str | None = None,
    *,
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


def create_project(
    project: QgsProject,
    compiled_config: CompiledConfig,
    feedback: QgsProcessingFeedback,
    *,
    store_metadata: bool = False,
) -> None:
    """Populate a QGIS project from a compiled configuration."""
    profiler.clear()

    layer_manager = LayerManager(
        project=project,
        config=compiled_config,
        map_theme_manager=MapThemeManager(project),
    )
    layout_manager = LayoutManager(
        project=project,
        layouts=compiled_config.layouts,
    )
    project_manager = ProjectManager(
        project=project,
        compiled_config=compiled_config,
    )
    layer_manager.load_layers(feedback)
    layout_manager.load_layouts(feedback)
    project_manager.write_project_properties(store_metadata=store_metadata)


def write_project(project: QgsProject, project_path: Path) -> None:
    """Write project to file, creating necessary directories if they do not exist."""
    if not project_path.parent.exists():
        project_path.parent.mkdir(parents=True, exist_ok=True)
    write_success = project.write(str(project_path))
    if not write_success:
        LOGGER.error("Could not write to project: %s", project_path)
        return
    LOGGER.info("Project written to %s", project_path)
