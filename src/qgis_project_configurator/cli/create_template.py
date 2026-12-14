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
from pathlib import Path
from typing import Protocol

from qgis.core import QgsProject

from qgis_project_configurator.api import (
    extract_configuration_template,
    format_template_yaml,
    write_configuration_template,
)
from qgis_project_configurator.cli.cli_utils import LoggingProcessingFeedback, run_qgis
from qgis_project_configurator.models import ConfigStyle, TemplatePlan


class CreateTemplateArgs(Protocol):
    """Arguments for the create-template subcommand."""

    project: Path
    config: Path
    style_directory: Path | None
    compact: bool
    dry_run: bool


def setup_parser(subparsers: argparse._SubParsersAction) -> None:
    """Register the create-template subcommand."""
    parser = subparsers.add_parser(
        "create-template", help="Create a template configuration file."
    )
    parser.add_argument(
        "--project",
        type=Path,
        help="QGIS project file to read from.",
        required=True,
    )
    parser.add_argument(
        "--config",
        type=Path,
        help="Config file to write to.",
        required=True,
    )
    parser.add_argument(
        "--style-directory",
        type=Path,
        help="Optional directory to write styles to.",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Use compact syntax for layers.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Print the configuration template and file paths that would be written, "
            "then exit without writing anything."
        ),
    )
    parser.set_defaults(func=_create_template)


@run_qgis
def _create_template(args: CreateTemplateArgs) -> None:
    project = QgsProject()
    if not project.read(str(args.project)):
        msg = "Could not read QGIS project"
        raise RuntimeError(msg)

    feedback = LoggingProcessingFeedback()
    config_style = ConfigStyle.COMPACT_LAYERS if args.compact else ConfigStyle.DEFAULT
    plan = extract_configuration_template(
        project=project,
        output_file=args.config,
        style_folder=args.style_directory,
        config_style=config_style,
        feedback=feedback,
    )
    if args.dry_run:
        _print_plan(plan)
        return
    write_configuration_template(plan, feedback=feedback)


def _print_plan(plan: TemplatePlan) -> None:
    print("Would write:")  # noqa: T201
    for path in plan.planned_files:
        print(path.resolve())  # noqa: T201
    print(format_template_yaml(plan.config, plan.config_style))  # noqa: T201
