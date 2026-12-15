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

import typing
from pathlib import Path

from qgis.core import (
    Qgis,
    QgsProcessingAlgorithm,
    QgsProcessingContext,
    QgsProcessingFeedback,
    QgsProcessingParameterFile,
    QgsProcessingParameterString,
    QgsProject,
)
from qgis.PyQt.QtWidgets import QMessageBox, QWidget
from qgis.utils import iface as utils_iface

from qgis_project_configurator.api import compile_config
from qgis_project_configurator.api import create_project as lib_create_project
from qgis_project_configurator_plugin.tools.parameters import CreateProjectParams
from qgis_project_configurator_plugin.ui.create_project_dialog import (
    CreateProjectDialog,
)
from qgis_project_configurator_plugin.utils import get_qgis_project_instance

if typing.TYPE_CHECKING:
    from qgis.gui import QgisInterface

iface = typing.cast("QgisInterface", utils_iface)


class CreateProjectAlgorithm(QgsProcessingAlgorithm):
    """Algorithm wrapper for create_project."""

    CONFIG_PATH = "CONFIG_PATH"
    STYLE_VARIANT = "STYLE_VARIANT"
    DATA_SOURCE = "DATA_SOURCE"

    def __init__(self) -> None:
        super().__init__()

    def name(self) -> str:  # noqa: D102
        return "create-project"

    @typing.override
    def displayName(self) -> str:
        return "Create project"

    @typing.override
    def initAlgorithm(
        self, configuration: dict[typing.Any, typing.Any] | None = None
    ) -> None:
        parameters = [
            QgsProcessingParameterFile(self.CONFIG_PATH, "Configuration file path"),
            QgsProcessingParameterString(
                self.STYLE_VARIANT, "Style variant", optional=True
            ),
            QgsProcessingParameterString(self.DATA_SOURCE, "Data Source"),
        ]
        for parameter in parameters:
            success = self.addParameter(parameter)
            # TODO: raise a custom exception, catch & cancel the process,
            # display an appropriate error message.
            if not success:
                pass

    @typing.override
    def flags(self) -> Qgis.ProcessingAlgorithmFlag:  # ty: ignore[unused-ignore-comment, invalid-method-override]
        return Qgis.ProcessingAlgorithmFlag.CanCancel

    def _get_params(
        self, parameters: dict[typing.Any, typing.Any], context: "QgsProcessingContext"
    ) -> CreateProjectParams:
        data_source = self.parameterAsString(parameters, self.DATA_SOURCE, context)
        if data_source and Path(data_source).is_file():
            data_source = Path(data_source)
        return CreateProjectParams(
            config_path=Path(
                self.parameterAsFile(parameters, self.CONFIG_PATH, context)
            ),
            style_variant=(
                self.parameterAsString(parameters, self.STYLE_VARIANT, context).strip()
                or None
            ),
            data_source=data_source,
        )

    def _check_for_empty_project_or_create_new(
        self,
    ) -> typing.Literal[False] | QgsProject:
        project = get_qgis_project_instance()
        if len(project.mapLayers()) > 0:
            msg_box = QMessageBox.question(
                iface.mainWindow(),
                "Project not empty",
                "Close the existing project or Cancel",
                QMessageBox.StandardButton.Close | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Close,
            )
            if msg_box == QMessageBox.StandardButton.Cancel:
                return False

            success = iface.newProject(promptToSaveFlag=True)
            if not success:
                pass  # TODO: handle fail?
        return project

    @typing.override
    def prepareAlgorithm(
        self,
        parameters: dict[typing.Any, typing.Any],
        context: "QgsProcessingContext",
        feedback: "QgsProcessingFeedback | None",
    ) -> bool:
        """Prepare stage of the processing algorithm.

        This runs in the main thread.
        Misuse the method to run the whole algorithm in the prepare stage. This
        is done because of:
          a. Postgresql layers can't be created in the background thread
            (possibly a bug)
          b. Layers can't be added to the project in the background thread and
            if layers are created in the background thread and added to be
            loaded using the context.addLayerToLoadOnCompletion() there is no
            simple way to control the layer tree structure and to which group
            the layers are added.
        """
        if feedback is None:
            msg = "Cannot access feedback"
            raise RuntimeError(msg)

        params = self._get_params(parameters, context)
        compiled_config = compile_config(
            config_path=params.config_path,
            data_source=params.data_source,
            style_variant=params.style_variant,
        )

        project = self._check_for_empty_project_or_create_new()
        if project is False:
            feedback.pushWarning("Cancelling.")
            return False

        map_canvas = iface.mapCanvas()
        if map_canvas is None:
            msg = "Cannot access map canvas"
            raise RuntimeError(msg)

        map_canvas.freeze(True)  # noqa: FBT003
        try:
            lib_create_project(
                project=project,
                compiled_config=compiled_config,
                feedback=feedback,
                store_metadata=True,
            )
        finally:
            map_canvas.freeze(False)  # noqa: FBT003
        return True

    @typing.override
    def processAlgorithm(
        self,
        parameters: dict[typing.Any, typing.Any],
        context: "QgsProcessingContext",
        feedback: "QgsProcessingFeedback | None",
    ) -> dict:
        """Run processing method in a background thread.

        Postgresql layers can't be created in the background thread so run the
        whole algorihm in the prepare stage.
        """
        return {}

    @typing.override
    def postProcessAlgorithm(
        self,
        context,  # noqa: ANN001
        feedback: "QgsProcessingFeedback | None",
    ) -> dict:
        """Post processing stage of the algorithm."""
        return {}

    @typing.override
    def createCustomParametersWidget(
        self, parent: QWidget | None = None
    ) -> QWidget | None:
        return CreateProjectDialog(self, parent=parent)

    @typing.override
    def shortHelpString(self) -> str:
        return (
            "<p>This tool creates a QGIS project from a map configuration file. "
            "Parameters:</p>"
            "<ul>"
            "<li>"
            "<b>Configuration file</b>: "
            "Select the map configuration file (yaml)."
            "</li>"
            "<li>"
            "<b>Data source</b>: "
            "Select the datasource from the options defined in the configuration file. "
            "The datasource could be overridden with a custom geopackage."
            "</li>"
            "<li>"
            "<b>Geopackage</b>: "
            "Custom geopackage used as a data source. "
            '"Custom geopackage" must be selected as a Data source. '
            "Not used if predefined data source is used."
            "</li>"
            "<li>"
            "<b>Style variant</b> [optional]: "
            "Select a style variant defined in the configuration file, "
            "or leave on Default to use default layer styles for all layers."
            "</li>"
            "</ul>"
        )

    @typing.override
    def createInstance(self) -> "CreateProjectAlgorithm":
        return CreateProjectAlgorithm()
