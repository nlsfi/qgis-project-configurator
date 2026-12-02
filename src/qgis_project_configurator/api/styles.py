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
from collections.abc import Sequence

from qgis.core import QgsMapLayer, QgsProject

from qgis_project_configurator.api.project import compile_config
from qgis_project_configurator.project_manager import read_creation_context
from qgis_project_configurator.style_exporter import StyleExporter

LOGGER = logging.getLogger(__name__)


def export_layer_styles(
    project: QgsProject,
    layers: Sequence[QgsMapLayer],
) -> None:
    """Export styles for the given layers back to their configured QML paths."""
    LOGGER.info("Exporting selected layer styles")
    context = read_creation_context(project)

    compiled_config = compile_config(
        config_path=context.config_path,
        data_source=context.data_source,
        style_variant=context.style_variant,
    )
    StyleExporter(
        project=project,
        config=compiled_config,
    ).export_layer_styles(layers=layers)
