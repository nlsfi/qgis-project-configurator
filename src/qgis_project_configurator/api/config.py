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

from qgis_project_configurator.config_compiler import ConfigCompiler
from qgis_project_configurator.models import CompiledConfig
from qgis_project_configurator.yaml_loader import load_config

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
