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

from unittest.mock import MagicMock

import pytest
from pytest_mock import MockerFixture

from qgis_project_configurator_plugin.utils import (
    get_qgis_project_instance,
)

MODULE = "qgis_project_configurator_plugin.utils"


class TestGetQgisProjectInstance:
    def test_returns_project_if_available(self, mocker: MockerFixture):
        mock_project = MagicMock()
        mocker.patch(
            f"{MODULE}.QgsProject.instance",
            return_value=mock_project,
        )

        result = get_qgis_project_instance()

        assert result == mock_project

    def test_raises_runtime_error_if_none(self, mocker: MockerFixture):
        mocker.patch(
            f"{MODULE}.QgsProject.instance",
            return_value=None,
        )

        with pytest.raises(RuntimeError, match="Cannot access QGIS project instance"):
            get_qgis_project_instance()
