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

from qgis.core import (
    QgsPrintLayout,
    QgsProcessingFeedback,
    QgsProject,
    QgsReadWriteContext,
    QgsVectorLayer,
)
from qgis.PyQt.QtXml import QDomDocument  # noqa: SC200

from qgis_project_configurator.models import PrintLayouts
from qgis_project_configurator.runtime_profiler import profile_function

LOGGER = logging.getLogger(__name__)


@profile_function("Load layouts")
def load_layouts(
    project: QgsProject,
    layouts: PrintLayouts,
    *,
    feedback: QgsProcessingFeedback | None = None,
) -> None:
    """Load print layouts into the QGIS project."""
    feedback = QgsProcessingFeedback() if feedback is None else feedback
    qgs_layout_manager = project.layoutManager()
    if qgs_layout_manager is None:
        feedback.reportError("Cannot access layout manager")
        return

    for layout_config in layouts:
        if feedback.isCanceled():
            return

        feedback.pushInfo(f"Loading layout from {layout_config.layout_file}")
        print_layout = QgsPrintLayout(project)
        print_layout.initializeDefaults()
        doc = _parse_template(layout_config.layout_file)
        _layout_items, success = print_layout.loadFromTemplate(
            doc, QgsReadWriteContext()
        )
        if not success:
            feedback.reportError(f"Cannot load layout from {layout_config.layout_file}")
            return

        if layout_config.atlas_coverage_layer_name:
            _configure_atlas(
                project, print_layout, layout_config.atlas_coverage_layer_name, feedback
            )

        qgs_layout_manager.addLayout(print_layout)


def _parse_template(layout_file: Path) -> QDomDocument:
    doc = QDomDocument()  # noqa: SC200
    doc.setContent(layout_file.read_text(encoding="utf-8"))
    return doc


def _configure_atlas(
    project: QgsProject,
    layout: QgsPrintLayout,
    coverage_layer_name: str,
    feedback: QgsProcessingFeedback,
) -> None:
    atlas = layout.atlas()
    if atlas is None:
        feedback.reportError("Cannot access atlas")
        return

    matching_layers = project.mapLayersByName(coverage_layer_name)
    if not matching_layers:
        msg = f"Atlas creation failed: coverage layer '{coverage_layer_name}' not found"
        raise RuntimeError(msg)

    layer = matching_layers[0]
    if not isinstance(layer, QgsVectorLayer):
        msg = "Atlas creation failed: coverage layer is not a vector layer"
        raise TypeError(msg)

    atlas.setEnabled(True)
    atlas.setCoverageLayer(layer)
