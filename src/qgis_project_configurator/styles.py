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
from collections.abc import Sequence
from pathlib import Path

from qgis.core import QgsMapLayer

from qgis_project_configurator.models import (
    DEFAULT_STYLE_CATEGORIES,
    LAYER_STYLE_FILE_PROPERTY,
    StyleCategoryFlags,
    StyleExportResult,
)


def save_style(
    layer: QgsMapLayer,
    style_path: Path,
    categories: StyleCategoryFlags = DEFAULT_STYLE_CATEGORIES,
) -> bool:
    """Save layer style to file."""
    style_path.parent.mkdir(parents=True, exist_ok=True)
    _msg, style_saved = layer.saveNamedStyle(
        uri=str(style_path),
        categories=typing.cast("QgsMapLayer.StyleCategory", categories),
    )
    return style_saved


def get_layer_style_path(layer: QgsMapLayer) -> Path | None:
    """Read a layer's style file property."""
    raw_style_path = layer.customProperty(LAYER_STYLE_FILE_PROPERTY)
    style_path = str(raw_style_path).strip() if raw_style_path else ""
    is_exportable = bool(style_path)
    return Path(style_path) if is_exportable else None


def export_layer_styles(
    layers: Sequence[QgsMapLayer],
    categories: StyleCategoryFlags = DEFAULT_STYLE_CATEGORIES,
) -> StyleExportResult:
    """Export styles for the given layers using their stored QML file property."""
    exported: list[str] = []
    failed: dict[str, str] = {}

    for layer in layers:
        layer_name = layer.name()
        style_path = get_layer_style_path(layer)
        if style_path is None:
            failed[layer_name] = f"No style file configured for layer '{layer_name}'."
            continue

        if save_style(layer, style_path, categories):
            exported.append(layer_name)
        else:
            failed[layer_name] = (
                f"Failed to save style for '{layer_name}' to '{style_path}'."
            )

    return StyleExportResult(exported_layers=exported, failed_layers=failed)
