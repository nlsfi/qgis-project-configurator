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
from typing import Any

import pytest
import yaml
from pytest_mock import MockerFixture
from qgis.core import (
    QgsProcessingException,  # ty: ignore[unused-ignore-comment, unresolved-import]
)

from qgis_project_configurator_plugin.ui.create_project_panel_widget import (
    CUSTOM_GPKG_LABEL,
    DEFAULT_STYLE_VARIANT_LABEL,
    CreateProjectPanelWidget,
)


def _write_config(
    tmp_path: Path,
    *,
    data_sources: dict[str, Any] | None = None,
    style_variants: list[str] | None = None,
    filename: str = "config.yaml",
) -> Path:
    config_file = tmp_path / filename
    payload: dict[str, Any] = {
        "data_sources": (
            data_sources
            if data_sources is not None
            else {
                "staging_db": {"type": "postgis"},
                "prod_db": {"type": "postgis"},
            }
        ),
        "style_variants": style_variants,
        "layer_tree": [],
    }
    config_file.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
    return config_file


def _combo_items(widget: CreateProjectPanelWidget) -> tuple[list[str], list[str]]:
    ds_items = [
        widget.data_source_combo_box.itemText(i)
        for i in range(widget.data_source_combo_box.count())
    ]
    variant_items = [
        widget.style_variant_combo_box.itemText(i)
        for i in range(widget.style_variant_combo_box.count())
    ]
    return ds_items, variant_items


class TestCreateProjectPanelWidgetPopulation:
    def test_initial_state_hides_geopackage_override_and_starts_empty(self) -> None:
        widget = CreateProjectPanelWidget()

        assert widget.data_source_combo_box.count() == 0
        assert widget.style_variant_combo_box.count() == 0
        assert widget.geopackage_file_label.isHidden() is True
        assert widget.geopackage_file_widget.isHidden() is True

    def test_populates_data_sources_and_style_variants_on_config_selection(
        self,
        tmp_path: Path,
    ) -> None:
        config_path = _write_config(
            tmp_path,
            style_variants=["dark", "print"],
        )
        widget = CreateProjectPanelWidget()

        widget.config_file_widget.setFilePath(str(config_path))

        ds_items, variant_items = _combo_items(widget)
        assert ds_items == ["staging_db", "prod_db", CUSTOM_GPKG_LABEL]
        assert variant_items == [DEFAULT_STYLE_VARIANT_LABEL, "dark", "print"]
        assert widget.style_variant_combo_box.itemData(0) == ""
        assert widget.style_variant_combo_box.itemData(1) == "dark"
        assert widget.style_variant_combo_box.itemData(2) == "print"

    def test_handles_empty_or_null_style_variants_in_config(
        self,
        tmp_path: Path,
    ) -> None:
        config_path = _write_config(tmp_path, style_variants=None)
        widget = CreateProjectPanelWidget()

        widget.config_file_widget.setFilePath(str(config_path))

        _, variant_items = _combo_items(widget)
        assert variant_items == [DEFAULT_STYLE_VARIANT_LABEL]
        assert widget.style_variant_combo_box.currentData() == ""

    def test_clears_combo_boxes_when_config_path_does_not_exist(
        self,
        tmp_path: Path,
    ) -> None:
        config_path = _write_config(tmp_path, style_variants=["dark"])
        widget = CreateProjectPanelWidget()
        widget.config_file_widget.setFilePath(str(config_path))
        assert widget.data_source_combo_box.count() == 3

        widget.config_file_widget.setFilePath(str(tmp_path / "missing.yaml"))

        assert widget.config is None
        assert widget.data_source_combo_box.count() == 0
        assert widget.style_variant_combo_box.count() == 0


class TestCreateProjectPanelWidgetGeopackageToggle:
    def test_toggles_geopackage_picker_visibility_with_custom_data_source(
        self,
        tmp_path: Path,
    ) -> None:
        config_path = _write_config(tmp_path)
        widget = CreateProjectPanelWidget()
        widget.config_file_widget.setFilePath(str(config_path))

        assert widget.geopackage_file_label.isHidden() is True
        assert widget.geopackage_file_widget.isHidden() is True

        widget.data_source_combo_box.setCurrentText(CUSTOM_GPKG_LABEL)
        assert widget.geopackage_file_label.isHidden() is False
        assert widget.geopackage_file_widget.isHidden() is False

        widget.data_source_combo_box.setCurrentText("prod_db")
        assert widget.geopackage_file_label.isHidden() is True
        assert widget.geopackage_file_widget.isHidden() is True

    def test_automatically_shows_geopackage_when_config_has_no_named_data_sources(
        self,
        tmp_path: Path,
    ) -> None:
        config_path = _write_config(tmp_path, data_sources={})
        widget = CreateProjectPanelWidget()

        widget.config_file_widget.setFilePath(str(config_path))

        assert widget.data_source_combo_box.currentText() == CUSTOM_GPKG_LABEL
        assert widget.geopackage_file_label.isHidden() is False
        assert widget.geopackage_file_widget.isHidden() is False


class TestCreateProjectPanelWidgetParameters:
    def test_creates_parameters_with_default_and_named_style_variant(
        self,
        tmp_path: Path,
    ) -> None:
        config_path = _write_config(tmp_path, style_variants=["dark", "print"])
        widget = CreateProjectPanelWidget()
        widget.config_file_widget.setFilePath(str(config_path))

        assert widget.createProcessingParameters() == {
            "CONFIG_PATH": str(config_path),
            "STYLE_VARIANT": "",
            "DATA_SOURCE": "staging_db",
        }

        widget.style_variant_combo_box.setCurrentText("print")
        widget.data_source_combo_box.setCurrentText("prod_db")
        params, errors = widget.createAndValidateParameters()
        assert errors == []
        assert params == {
            "CONFIG_PATH": str(config_path),
            "STYLE_VARIANT": "print",
            "DATA_SOURCE": "prod_db",
        }

    def test_creates_parameters_using_custom_geopackage_path(
        self,
        tmp_path: Path,
    ) -> None:
        config_path = _write_config(tmp_path)
        custom_gpkg = tmp_path / "override.gpkg"
        widget = CreateProjectPanelWidget()
        widget.config_file_widget.setFilePath(str(config_path))

        widget.data_source_combo_box.setCurrentText(CUSTOM_GPKG_LABEL)
        widget.geopackage_file_widget.setFilePath(str(custom_gpkg))

        assert widget.createProcessingParameters() == {
            "CONFIG_PATH": str(config_path),
            "STYLE_VARIANT": "",
            "DATA_SOURCE": str(custom_gpkg),
        }

    def test_set_parameters_restores_named_source_and_variant(
        self,
        tmp_path: Path,
    ) -> None:
        config_path = _write_config(tmp_path, style_variants=["dark", "print"])
        widget = CreateProjectPanelWidget()

        widget.setParameters(
            {
                "CONFIG_PATH": str(config_path),
                "STYLE_VARIANT": "dark",
                "DATA_SOURCE": "prod_db",
            }
        )

        assert widget.createProcessingParameters() == {
            "CONFIG_PATH": str(config_path),
            "STYLE_VARIANT": "dark",
            "DATA_SOURCE": "prod_db",
        }

    def test_set_parameters_restores_custom_geopackage_and_falls_back_on_unknown_variant(
        self,
        tmp_path: Path,
    ) -> None:
        config_path = _write_config(tmp_path, style_variants=["dark"])
        custom_gpkg = tmp_path / "local.gpkg"
        widget = CreateProjectPanelWidget()

        widget.setParameters(
            {
                "CONFIG_PATH": str(config_path),
                "STYLE_VARIANT": "removed_variant",
                "DATA_SOURCE": str(custom_gpkg),
            }
        )

        assert widget.data_source_combo_box.currentText() == CUSTOM_GPKG_LABEL
        assert widget.geopackage_file_widget.isHidden() is False
        assert (
            widget.style_variant_combo_box.currentText() == DEFAULT_STYLE_VARIANT_LABEL
        )
        assert widget.createProcessingParameters() == {
            "CONFIG_PATH": str(config_path),
            "STYLE_VARIANT": "",
            "DATA_SOURCE": str(custom_gpkg),
        }

    def test_wraps_unexpected_error_in_processing_exception(
        self,
        mocker: MockerFixture,
    ) -> None:
        widget = CreateProjectPanelWidget()
        mocker.patch.object(
            widget,
            "_get_current_data_source",
            side_effect=RuntimeError("boom"),
        )

        with pytest.raises(QgsProcessingException, match="Invalid parameters: boom"):
            widget.createProcessingParameters()
