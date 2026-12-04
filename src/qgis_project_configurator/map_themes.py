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

from qgis.core import QgsMapThemeCollection, QgsProcessingFeedback, QgsProject

from qgis_project_configurator.models import MapThemes

LOGGER = logging.getLogger(__name__)


def add_map_themes(
    project: QgsProject,
    themes: MapThemes,
    *,
    feedback: QgsProcessingFeedback | None = None,
) -> None:
    """Add map themes and their layers to the QGIS project."""
    feedback = QgsProcessingFeedback() if feedback is None else feedback
    theme_collection = project.mapThemeCollection()
    if theme_collection is None:
        feedback.reportError("Cannot access map theme collection")
        return

    for theme_name, layers in themes.items():
        theme_record = QgsMapThemeCollection.MapThemeRecord()
        for layer in layers:
            feedback.pushDebugInfo(
                f"Adding layer {layer.name()} to map theme {theme_name}"
            )
            layer_record = QgsMapThemeCollection.MapThemeLayerRecord(layer)
            theme_record.addLayerRecord(layer_record)
        theme_collection.insert(theme_name, theme_record)
