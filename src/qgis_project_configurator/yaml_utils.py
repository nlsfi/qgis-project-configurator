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
from typing import IO, Any

import yaml

from qgis_project_configurator.models import ConfigStyle


class _Loader(yaml.SafeLoader):
    def __init__(self, stream: IO[Any]) -> None:
        # use file path as root directory, fallback to cwd
        if hasattr(stream, "name"):
            self.root_directory = Path(stream.name).parent
        else:
            self.root_directory = Path.cwd()
        super().__init__(stream)


def _include_constructor(loader: _Loader, node: yaml.nodes.ScalarNode) -> Any:  # noqa: ANN401
    include_path_relative = loader.construct_scalar(node)
    include_path = (loader.root_directory / include_path_relative).resolve()
    # recursively load the included file to handle include within include
    with include_path.open("r", encoding="utf-8") as f:
        return yaml.load(f, _Loader)  # noqa: S506 # nosec B506


_Loader.add_constructor("!include", _include_constructor)


def load_config(path: Path):  # noqa: ANN201
    """Load a configuration file using custom YAML loader."""
    with path.open() as f:
        # The below call is not unsafe: our custom loader inherits yaml.SafeLoader
        return yaml.load(f, _Loader)  # noqa: S506 # nosec B506


def format_template_yaml(
    config: dict[str, Any],
    config_style: ConfigStyle = ConfigStyle.DEFAULT,
) -> str:
    """Serialize a template configuration dict to a YAML string."""

    class _TemplateDumper(yaml.SafeDumper):
        pass

    def _dict_representer(
        dumper: yaml.SafeDumper,
        data: dict[str, Any],
    ) -> yaml.nodes.MappingNode:
        is_layer = "vector_layer" in data
        is_compact = is_layer and config_style == ConfigStyle.COMPACT_LAYERS
        return dumper.represent_mapping(
            "tag:yaml.org,2002:map",
            data,
            flow_style=is_compact,
        )

    _TemplateDumper.add_representer(dict, _dict_representer)

    return yaml.dump(
        config,
        Dumper=_TemplateDumper,
        sort_keys=False,
        default_flow_style=False,
        width=float("inf"),
    )


def write_template_yaml(
    config: dict[str, Any],
    output_file: Path,
    config_style: ConfigStyle = ConfigStyle.DEFAULT,
) -> None:
    """Write a template configuration dict to a YAML file."""
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(
        format_template_yaml(config, config_style=config_style),
        encoding="utf-8",
    )
