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

import argparse
import json
import logging
from dataclasses import asdict
from pathlib import Path
from typing import Protocol

from qgis.core import QgsProject

from qgis_project_configurator.api import compile_config, create_project, write_project
from qgis_project_configurator.cli.cli_utils import LoggingProcessingFeedback, run_qgis
from qgis_project_configurator.models import CompiledConfig

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s %(message)s",
)

LOGGER = logging.getLogger(__name__)


class CreateProjectArgs(Protocol):
    """Arguments for the create-project subcommand."""

    project: Path
    config: Path
    data_source: str | Path
    style_variant: str
    dry_run: bool
    store_metadata: bool


def setup_parser(subparsers: argparse._SubParsersAction) -> None:
    """Register the create-project subcommand."""
    parser = subparsers.add_parser("create-project", help="Create a QGIS project.")
    parser.add_argument(
        "--project",
        type=Path,
        help="QGIS project file to write to.",
        required=True,
    )
    parser.add_argument(
        "--config",
        type=Path,
        help="Config definition to read from.",
        required=True,
    )
    parser.add_argument(
        "--data-source",
        type=_str_or_path,
        help=(
            "Data source to load layers from. Either a source defined "
            "in the config file, or a file path to a geopackage."
        ),
        required=True,
    )
    parser.add_argument(
        "--style-variant",
        type=str,
        help="Which style variant to use.",
    )
    parser.add_argument(
        "--store-metadata",
        action="store_true",
        help=(
            "Store project creation metadata (config file location, "
            "style variant) into the created qgis project."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Compile the configuration using the provided arguments, "
            "print it and then exit without writing anything."
        ),
    )
    parser.set_defaults(func=_create_project)


def _str_or_path(value: str) -> str | Path:
    path = Path(value)
    if path.exists():
        return path
    return value


def _create_project(args: CreateProjectArgs) -> None:
    compiled = compile_config(
        config_path=args.config,
        data_source=args.data_source,
        style_variant=args.style_variant,
        project_dir=args.project.parent,
    )
    if args.dry_run:
        print(json.dumps(asdict(compiled), indent=2, default=str))  # noqa: T201
        return

    _build_and_write_project(compiled, args.project, store_metadata=args.store_metadata)


@run_qgis
def _build_and_write_project(
    compiled: CompiledConfig,
    project_path: Path,
    *,
    store_metadata: bool,
) -> None:
    project = QgsProject()
    create_project(
        project=project,
        compiled_config=compiled,
        store_metadata=store_metadata,
        feedback=LoggingProcessingFeedback(),
    )
    write_project(project, project_path)
