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

from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, call

import pytest
from pytest_mock import MockerFixture
from qgis.core import Qgis
from qgis.PyQt.QtWidgets import QMessageBox

from qgis_project_configurator_plugin.algorithms.create_project import (
    CreateProjectAlgorithm,
)
from qgis_project_configurator_plugin.tools.parameters import CreateProjectParams

if TYPE_CHECKING:
    from qgis.gui import QgisInterface

MODULE = "qgis_project_configurator_plugin.algorithms.create_project"


@pytest.fixture
def algorithm() -> CreateProjectAlgorithm:
    return CreateProjectAlgorithm()


def _patch_algorithm_params(
    algorithm: CreateProjectAlgorithm,
    mocker: MockerFixture,
    *,
    config_path: str = "/path/to/config.yaml",
    style_variant: str = "selected_style_variant",
    data_source: str = "selected_data_source",
) -> None:
    mocker.patch.object(algorithm, "parameterAsFile", return_value=config_path)
    string_params = {
        algorithm.STYLE_VARIANT: style_variant,
        algorithm.DATA_SOURCE: data_source,
    }
    mocker.patch.object(
        algorithm,
        "parameterAsString",
        side_effect=lambda _params, name, _ctx: string_params[name],
    )


class TestAlgorithmMetadataAndParameters:
    def test_algorithm_metadata(self, algorithm: CreateProjectAlgorithm) -> None:
        assert algorithm.name() == "create-visualization-project"
        assert algorithm.displayName() == "Create a visualization project"
        assert algorithm.flags() == Qgis.ProcessingAlgorithmFlag.CanCancel

        new_instance = algorithm.createInstance()
        assert isinstance(new_instance, CreateProjectAlgorithm)

    def test_init_algorithm_registers_parameters(
        self, algorithm: CreateProjectAlgorithm, mocker: MockerFixture
    ) -> None:
        mock_add_parameter = mocker.patch.object(
            algorithm, "addParameter", return_value=True
        )
        algorithm.initAlgorithm()

        assert mock_add_parameter.call_count == 3

    def test_get_params_with_predefined_data_source(
        self, algorithm: CreateProjectAlgorithm, mocker: MockerFixture
    ) -> None:
        _patch_algorithm_params(algorithm, mocker)

        params = algorithm._get_params({}, MagicMock())

        assert params == CreateProjectParams(
            config_path=Path("/path/to/config.yaml"),
            style_variant="selected_style_variant",
            data_source="selected_data_source",
        )

    def test_get_params_with_custom_gpkg_path(
        self,
        algorithm: CreateProjectAlgorithm,
        mocker: MockerFixture,
        tmp_path: Path,
    ) -> None:
        gpkg_path = tmp_path / "custom.gpkg"
        gpkg_path.touch()
        _patch_algorithm_params(algorithm, mocker, data_source=str(gpkg_path))

        params = algorithm._get_params({}, MagicMock())

        assert params == CreateProjectParams(
            config_path=Path("/path/to/config.yaml"),
            style_variant="selected_style_variant",
            data_source=gpkg_path,
        )
        assert isinstance(params.data_source, Path)


class TestProjectPreparation:
    def test_returns_instance_if_qgis_project_already_empty(
        self, algorithm: CreateProjectAlgorithm, mocker: MockerFixture
    ) -> None:
        mock_project = MagicMock()
        mock_project.mapLayers.return_value = {}
        mocker.patch(
            f"{MODULE}.get_qgis_project_instance",
            return_value=mock_project,
        )

        result = algorithm._check_for_empty_project_or_create_new()

        assert result == mock_project

    def test_returns_false_if_project_not_empty_and_user_cancels(
        self, algorithm: CreateProjectAlgorithm, mocker: MockerFixture
    ) -> None:
        mock_project = MagicMock()
        mock_project.mapLayers.return_value = {"layer1": "dummy_layer"}
        mocker.patch(
            f"{MODULE}.get_qgis_project_instance",
            return_value=mock_project,
        )
        mocker.patch(
            f"{MODULE}.QMessageBox.question",
            return_value=QMessageBox.StandardButton.Cancel,
        )

        result = algorithm._check_for_empty_project_or_create_new()

        assert result is False

    def test_returns_project_instance_if_project_not_empty_and_user_closes_project(
        self,
        algorithm: CreateProjectAlgorithm,
        mocker: MockerFixture,
        qgis_iface: "QgisInterface",
    ) -> None:
        mock_project = MagicMock()
        mock_project.mapLayers.return_value = {"layer1": "dummy_layer"}
        mocker.patch(
            f"{MODULE}.get_qgis_project_instance",
            return_value=mock_project,
        )
        mocker.patch(
            f"{MODULE}.QMessageBox.question",
            return_value=QMessageBox.StandardButton.Close,
        )
        mock_new_project = mocker.patch.object(
            qgis_iface, "newProject", return_value=True
        )

        result = algorithm._check_for_empty_project_or_create_new()

        mock_new_project.assert_called_once_with(promptToSaveFlag=True)
        assert result == mock_project


class TestPrepareAlgorithm:
    @pytest.fixture
    def default_params(self) -> CreateProjectParams:
        return CreateProjectParams(
            config_path=Path("/fake/config.yaml"),
            style_variant="style",
            data_source="db",
        )

    def test_raises_if_feedback_none(self, algorithm: CreateProjectAlgorithm) -> None:
        with pytest.raises(RuntimeError, match="Cannot access feedback"):
            algorithm.prepareAlgorithm({}, MagicMock(), feedback=None)

    def test_compilation_error_aborts_before_closing_project(
        self,
        algorithm: CreateProjectAlgorithm,
        default_params: CreateProjectParams,
        mocker: MockerFixture,
    ) -> None:
        mocker.patch.object(algorithm, "_get_params", return_value=default_params)
        mocker.patch(f"{MODULE}.compile_config", side_effect=ValueError("Invalid YAML"))
        mock_check_project = mocker.patch.object(
            algorithm, "_check_for_empty_project_or_create_new"
        )

        with pytest.raises(ValueError, match="Invalid YAML"):
            algorithm.prepareAlgorithm({}, MagicMock(), MagicMock())

        mock_check_project.assert_not_called()

    def test_cancelled_if_project_check_cancelled(
        self,
        algorithm: CreateProjectAlgorithm,
        default_params: CreateProjectParams,
        mocker: MockerFixture,
    ) -> None:
        mock_feedback = MagicMock()
        mocker.patch.object(algorithm, "_get_params", return_value=default_params)
        mocker.patch(f"{MODULE}.compile_config")
        mocker.patch.object(
            algorithm, "_check_for_empty_project_or_create_new", return_value=False
        )

        result = algorithm.prepareAlgorithm({}, MagicMock(), mock_feedback)

        assert result is False
        mock_feedback.pushWarning.assert_called_once_with("Cancelling.")

    def test_raises_if_no_map_canvas(
        self,
        algorithm: CreateProjectAlgorithm,
        default_params: CreateProjectParams,
        mocker: MockerFixture,
        qgis_iface: "QgisInterface",
    ) -> None:
        mocker.patch.object(algorithm, "_get_params", return_value=default_params)
        mocker.patch(f"{MODULE}.compile_config")
        mocker.patch.object(
            algorithm,
            "_check_for_empty_project_or_create_new",
            return_value=MagicMock(),
        )
        mocker.patch.object(qgis_iface, "mapCanvas", return_value=None)

        with pytest.raises(RuntimeError, match="Cannot access map canvas"):
            algorithm.prepareAlgorithm({}, MagicMock(), MagicMock())

    def test_success_compiles_and_creates_project(
        self,
        algorithm: CreateProjectAlgorithm,
        default_params: CreateProjectParams,
        mocker: MockerFixture,
        qgis_iface: "QgisInterface",
    ) -> None:
        mock_feedback = MagicMock()
        mock_context = MagicMock()
        mock_project = MagicMock()
        mock_canvas = MagicMock()
        mock_compiled = MagicMock()

        mocker.patch.object(algorithm, "_get_params", return_value=default_params)
        mock_compile = mocker.patch(
            f"{MODULE}.compile_config", return_value=mock_compiled
        )
        mocker.patch.object(
            algorithm,
            "_check_for_empty_project_or_create_new",
            return_value=mock_project,
        )
        mocker.patch.object(qgis_iface, "mapCanvas", return_value=mock_canvas)
        mock_lib_create = mocker.patch(f"{MODULE}.lib_create_project")

        result = algorithm.prepareAlgorithm({}, mock_context, mock_feedback)

        assert result is True
        mock_compile.assert_called_once_with(
            config_path=Path("/fake/config.yaml"),
            data_source="db",
            style_variant="style",
        )
        assert mock_canvas.freeze.call_args_list == [call(True), call(False)]
        mock_lib_create.assert_called_once_with(
            project=mock_project,
            compiled_config=mock_compiled,
            feedback=mock_feedback,
            store_metadata=True,
        )

    def test_unfreezes_canvas_on_exception(
        self,
        algorithm: CreateProjectAlgorithm,
        default_params: CreateProjectParams,
        mocker: MockerFixture,
        qgis_iface: "QgisInterface",
    ) -> None:
        mock_canvas = MagicMock()

        mocker.patch.object(algorithm, "_get_params", return_value=default_params)
        mocker.patch(f"{MODULE}.compile_config")
        mocker.patch.object(
            algorithm,
            "_check_for_empty_project_or_create_new",
            return_value=MagicMock(),
        )
        mocker.patch.object(qgis_iface, "mapCanvas", return_value=mock_canvas)
        mocker.patch(
            f"{MODULE}.lib_create_project", side_effect=ValueError("Test crash")
        )

        with pytest.raises(ValueError, match="Test crash"):
            algorithm.prepareAlgorithm({}, MagicMock(), MagicMock())

        assert mock_canvas.freeze.call_args_list == [call(True), call(False)]
