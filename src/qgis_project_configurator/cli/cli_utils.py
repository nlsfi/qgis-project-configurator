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

import logging
from collections.abc import Callable
from functools import wraps

from qgis.core import QgsApplication, QgsProcessingFeedback

LOGGER = logging.getLogger(__name__)


class LoggingProcessingFeedback(QgsProcessingFeedback):
    """Processing feedback implementation that forwards messages to Python logging."""

    def setProgressText(self, text: str | None) -> None:  # noqa: N802
        """Log progress text at INFO level and forward to parent feedback handler."""
        if text is not None:
            LOGGER.info(text)
        super().setProgressText(text)

    def pushInfo(self, info: str | None) -> None:  # noqa: N802
        """Log general information at INFO level."""
        if info is not None:
            LOGGER.info(info)
        super().pushInfo(info)

    def pushWarning(self, warning: str | None) -> None:  # noqa: N802
        """Log general warnings at WARNING level."""
        if warning is not None:
            LOGGER.warning(warning)
        super().pushWarning(warning)

    def pushCommandInfo(self, info: str | None) -> None:  # noqa: N802
        """Log command information at INFO level."""
        if info is not None:
            LOGGER.debug(info)
        super().pushCommandInfo(info)

    def pushDebugInfo(self, info: str | None) -> None:  # noqa: N802
        """Log debug information at DEBUG level."""
        if info is not None:
            LOGGER.debug(info)
        super().pushDebugInfo(info)

    def pushConsoleInfo(self, info: str | None) -> None:  # noqa: N802
        """Log console output at INFO level."""
        if info is not None:
            LOGGER.debug(info)
        super().pushConsoleInfo(info)

    def reportError(self, error: str | None, fatalError: bool = False) -> None:  # noqa: FBT001, FBT002, N802, N803
        """Log errors at CRITICAL or ERROR level."""
        if error is not None:
            if fatalError:
                LOGGER.critical(error)
            else:
                LOGGER.error(error)
        super().reportError(error, fatalError)


def run_qgis[**P, R](func: Callable[P, R]) -> Callable[P, R]:
    """Run a function with a headless QGIS application."""

    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        LOGGER.info("creating qgis")
        qgs = QgsApplication([], GUIenabled=False)  # noqa: SC200
        LOGGER.info("initializing qgis")
        qgs.initQgis()
        try:
            return func(*args, **kwargs)
        finally:
            LOGGER.info("Exiting qgis")
            qgs.exitQgis()

    return wrapper
