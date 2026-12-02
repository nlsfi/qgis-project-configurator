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
from unittest.mock import MagicMock

import pytest
from pytest_mock import MockerFixture

from qgis_project_configurator.api import export_layer_styles
from qgis_project_configurator.models import ProjectCreationContext

MODULE = "qgis_project_configurator.api.styles"


def test_export_layer_styles_compiles_from_context_and_exports(
    mocker: MockerFixture,
) -> None:
    context = ProjectCreationContext(
        config_path=Path("/path/to/config.yaml"),
        data_source="db",
        style_variant="public",
    )
    mock_read_context = mocker.patch(
        f"{MODULE}.read_creation_context", return_value=context
    )
    mock_compile = mocker.patch(f"{MODULE}.compile_config")
    mock_exporter_cls = mocker.patch(f"{MODULE}.StyleExporter")

    mock_project = MagicMock()
    mock_layers = [MagicMock()]

    export_layer_styles(project=mock_project, layers=mock_layers)

    mock_read_context.assert_called_once_with(mock_project)
    mock_compile.assert_called_once_with(
        config_path=Path("/path/to/config.yaml"),
        data_source="db",
        style_variant="public",
    )
    mock_exporter_cls.assert_called_once_with(
        project=mock_project,
        config=mock_compile.return_value,
    )
    mock_exporter_cls.return_value.export_layer_styles.assert_called_once_with(
        layers=mock_layers
    )


@pytest.mark.parametrize("error_cls", [ValueError, FileNotFoundError])
def test_export_layer_styles_propagates_metadata_errors(
    mocker: MockerFixture,
    error_cls: type[Exception],
) -> None:
    mocker.patch(f"{MODULE}.read_creation_context", side_effect=error_cls("bad meta"))
    mock_exporter_cls = mocker.patch(f"{MODULE}.StyleExporter")

    with pytest.raises(error_cls):
        export_layer_styles(project=MagicMock(), layers=[])

    mock_exporter_cls.assert_not_called()
