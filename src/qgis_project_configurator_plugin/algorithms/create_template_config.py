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

import functools
import operator
import typing
from pathlib import Path
from typing import Any

from qgis.core import (
    Qgis,
    QgsMapLayer,
    QgsProcessingAlgorithm,
    QgsProcessingContext,
    QgsProcessingException,  # ty: ignore[unresolved-import] (qgis 3 compatibility)
    QgsProcessingFeedback,
    QgsProcessingOutputFile,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFileDestination,
    QgsProcessingParameterFolderDestination,
)

from qgis_project_configurator.api import create_configuration_template
from qgis_project_configurator.models import (
    DEFAULT_STYLE_CATEGORIES,
    ConfigStyle,
    StyleCategoryFlags,
)
from qgis_project_configurator_plugin.ui.export_styles_dialog import (
    STYLE_CATEGORY_OPTIONS,
)

DEFAULT_CATEGORY_INDICES: list[int] = [
    index
    for index, option in enumerate(STYLE_CATEGORY_OPTIONS)
    if option.enabled_by_default
]


def _combine_selected_categories(indices: list[int]) -> StyleCategoryFlags | None:
    if not indices:
        return None
    if len(indices) == len(STYLE_CATEGORY_OPTIONS):
        return QgsMapLayer.StyleCategory.AllStyleCategories
    flags = [STYLE_CATEGORY_OPTIONS[i].style_category_flags for i in indices]
    return functools.reduce(operator.ior, flags)


class CreateTemplateMapConfig(QgsProcessingAlgorithm):
    """Algorithm wrapper for create_template."""

    OUTPUT = "OUTPUT"
    STYLE_FOLDER = "STYLE_FOLDER"
    STYLE_CATEGORIES = "STYLE_CATEGORIES"
    USE_COMPACT_CONFIG = "USE_COMPACT_CONFIG"

    def __init__(self) -> None:
        super().__init__()

    def name(self) -> str:
        """Return algorithm name."""
        return "create-template-map-configuration"

    @typing.override
    def displayName(self) -> str:
        return "Create a template map configuration"

    @typing.override
    def initAlgorithm(self, configuration: dict[Any, Any] | None = None) -> None:
        parameters = [
            QgsProcessingParameterFileDestination(
                self.OUTPUT,
                "Configuration file path",
                fileFilter="Map Configuration file (*.yaml)",
            ),
            QgsProcessingParameterFolderDestination(
                self.STYLE_FOLDER,
                "Export styles to a folder",
                optional=True,
                defaultValue="",
            ),
            QgsProcessingParameterEnum(
                self.STYLE_CATEGORIES,
                "Style categories to save (when exporting styles)",
                options=[opt.label for opt in STYLE_CATEGORY_OPTIONS],
                allowMultiple=True,
                defaultValue=DEFAULT_CATEGORY_INDICES,
                optional=True,
            ),
            QgsProcessingParameterBoolean(
                self.USE_COMPACT_CONFIG,
                "Use compact syntax style for layers",
                defaultValue=False,
            ),
        ]
        for parameter in parameters:
            success = self.addParameter(parameter)
            # TODO: raise a custom exception, catch & cancel the process,
            # display an appropriate error message.
            if not success:
                pass
        success = self.addOutput(
            QgsProcessingOutputFile(self.OUTPUT, "Configuration file path")
        )
        if not success:
            pass

    @typing.override
    def flags(self) -> Qgis.ProcessingAlgorithmFlag:  # ty: ignore[unused-ignore-comment, invalid-method-override]
        return Qgis.ProcessingAlgorithmFlag.CanCancel

    @typing.override
    def prepareAlgorithm(
        self,
        parameters: dict[Any, Any],
        context: "QgsProcessingContext",
        feedback: "QgsProcessingFeedback | None",
    ) -> bool:
        """Prepare stage of the processing algorithm.

        This runs in the main thread.
        """
        if feedback is None:
            msg = "Cannot access feedback"
            raise RuntimeError(msg)
        self.output_path = Path(
            self.parameterAsFileOutput(parameters, self.OUTPUT, context)
        )
        raw_style_folder = self.parameterAsFileOutput(
            parameters, self.STYLE_FOLDER, context
        )
        output_style_folder = Path(raw_style_folder) if raw_style_folder else None

        selected_indices = self.parameterAsEnums(
            parameters, self.STYLE_CATEGORIES, context
        )
        style_categories = _combine_selected_categories(selected_indices)
        if output_style_folder is not None and style_categories is None:
            msg = (
                "Select at least one style category when exporting styles to a folder."
            )
            raise QgsProcessingException(msg)

        use_compact = self.parameterAsBool(parameters, self.USE_COMPACT_CONFIG, context)
        config_style = (
            ConfigStyle.COMPACT_LAYERS if use_compact else ConfigStyle.DEFAULT
        )

        project = context.project()
        if project is None:
            msg = "Cannot get qgis project from processing context."
            raise RuntimeError(msg)

        create_configuration_template(
            project,
            self.output_path,
            style_folder=output_style_folder,
            style_categories=(
                style_categories
                if style_categories is not None
                else DEFAULT_STYLE_CATEGORIES
            ),
            config_style=config_style,
            feedback=feedback,
        )

        return True

    @typing.override
    def processAlgorithm(
        self,
        parameters: dict[Any, Any],
        context: "QgsProcessingContext",
        feedback: "QgsProcessingFeedback | None",
    ) -> dict[str, str]:
        """Run processing method in a background thread."""
        return {self.OUTPUT: str(self.output_path)}

    @typing.override
    def postProcessAlgorithm(
        self,
        context: "QgsProcessingContext",
        feedback: "QgsProcessingFeedback | None",
    ) -> dict:
        """Run post processing stage of the algorithm."""
        return {}

    @typing.override
    def shortHelpString(self) -> str:
        return (
            "<p>This tool creates a template map configuration. Parameters:</p>"
            "<ul>"
            "<li>"
            "<b>Style categories to save</b> [optional]: "
            "Select which style categories (e.g. Symbology, Labels) "
            "are written to exported QML files when a style folder is specified."
            "</li>"
            "<li>"
            "<b>Use compact syntax style for layers</b>: "
            "Formats layers on a single line in the resulting YAML."
            "</li>"
            "<li>"
            "<b>Configuration file path</b>: "
            "File where to save configuration template."
            "</li>"
            "<li>"
            "<b>Export styles to a folder</b> [optional]: "
            "Define a folder if you want to save styles. "
            "If not given, no styles for layers are defined in the configuration."
            "</li>"
            "</ul>"
        )

    @typing.override
    def createInstance(self) -> "CreateTemplateMapConfig":
        return CreateTemplateMapConfig()
