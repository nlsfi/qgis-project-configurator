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

from collections.abc import Sequence
from pathlib import Path

import pytest
from pytest_mock import MockerFixture
from qgis.core import (
    QgsCoordinateTransformContext,
    QgsLayerTreeGroup,
    QgsLayerTreeLayer,
    QgsProcessingFeedback,
    QgsProject,
    QgsVectorFileWriter,
    QgsVectorLayer,
)

from qgis_project_configurator.layer_manager import LayerManager
from qgis_project_configurator.map_theme_manager import MapThemeManager
from qgis_project_configurator.models import (
    LAYER_STYLE_FILE_PROPERTY,
    CompiledConfig,
    DataSource,
    EmbeddedLayerGroup,
    GpkgSource,
    LayerGroup,
    LayerTree,
    PostgisSource,
    ProjectCreationContext,
    Scale,
    VectorLayer,
)


class RecordingFeedback(QgsProcessingFeedback):
    """QGIS processing feedback to record reported error strings."""

    def __init__(self) -> None:
        super().__init__()
        self.errors: list[str] = []

    def reportError(self, error: str | None, fatalError: bool = False) -> None:  # noqa: N802, N803
        del fatalError  # Intentionally consume error arg
        if error is not None:
            self.errors.append(error)


@pytest.fixture
def sample_gpkg(tmp_path: Path) -> Path:
    """Create a tiny GeoPackage with 'countries' and 'rivers' tables."""
    gpkg_path = tmp_path / "data.gpkg"
    for table in ("countries", "rivers"):
        layer = QgsVectorLayer("Point?crs=epsg:4326", table, "memory")
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName = "GPKG"
        options.layerName = table
        if gpkg_path.exists():
            options.actionOnExistingFile = (
                QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
            )
        error, msg, _, _ = QgsVectorFileWriter.writeAsVectorFormatV3(
            layer,
            str(gpkg_path),
            QgsCoordinateTransformContext(),
            options,
        )
        assert error == QgsVectorFileWriter.WriterError.NoError, msg
    return gpkg_path


def _vector_node(
    name: str,
    data_source: DataSource,
    *,
    style_file: Path | None = None,
    scale: Scale | None = None,
    map_themes: Sequence[str] = (),
) -> VectorLayer:
    scale = scale or Scale(min=None, max=None)
    return VectorLayer(
        name=name,
        data_source=data_source,
        scale=scale,
        map_theme_names=list(map_themes),
        style_file=style_file,
    )


def _load_into_project(
    layer_tree: LayerTree,
    *,
    project: QgsProject | None = None,
    feedback: RecordingFeedback | None = None,
    store_metadata: bool = False,
) -> tuple[QgsProject, RecordingFeedback]:
    project = project or QgsProject()
    feedback = feedback or RecordingFeedback()
    compiled = CompiledConfig(
        layer_tree=layer_tree,
        project_properties=[],
        layouts=[],
        metadata={},
        context=ProjectCreationContext(
            config_path=Path("/fake/config.yaml"),
            data_source="gpkg",
            style_variant=None,
        ),
    )
    manager = LayerManager(
        project=project,
        config=compiled,
        map_theme_manager=MapThemeManager(project),
        store_metadata=store_metadata,
        feedback=feedback,
    )
    manager.load_layers()
    return project, feedback


class TestLayerTreeAndHierarchy:
    def test_loads_nested_groups_and_gpkg_layers_collapsed(
        self, sample_gpkg: Path
    ) -> None:
        tree: LayerTree = [
            _vector_node(
                "countries",
                GpkgSource(type="gpkg", path=sample_gpkg, table="countries"),
            ),
            LayerGroup(
                name="water",
                children=[
                    _vector_node(
                        "rivers",
                        GpkgSource(type="gpkg", path=sample_gpkg, table="rivers"),
                    )
                ],
            ),
        ]

        project, feedback = _load_into_project(tree)

        assert feedback.errors == []
        assert feedback.progress() == pytest.approx(100.0)

        root = project.layerTreeRoot()
        assert root is not None
        top_children = root.children()
        assert [node.name() for node in top_children] == ["countries", "water"]

        countries_node = top_children[0]
        assert isinstance(countries_node, QgsLayerTreeLayer)
        assert countries_node.isExpanded() is False

        water_group = top_children[1]
        assert isinstance(water_group, QgsLayerTreeGroup)
        assert water_group.isExpanded() is False
        assert [child.name() for child in water_group.children()] == ["rivers"]

    def test_loads_embedded_group_from_external_project(
        self, tmp_path: Path, sample_gpkg: Path
    ) -> None:
        source_qgs = tmp_path / "external.qgs"
        source_project = QgsProject()
        source_root = source_project.layerTreeRoot()
        assert source_root is not None
        basemap_group = source_root.addGroup("basemap")
        assert basemap_group is not None
        ext_layer = QgsVectorLayer(
            f"{sample_gpkg}|layername=countries", "countries", "ogr"
        )
        source_project.addMapLayer(ext_layer, addToLegend=False)
        basemap_group.addLayer(ext_layer)
        assert source_project.write(str(source_qgs))

        project, feedback = _load_into_project(
            [EmbeddedLayerGroup(name="basemap", source=source_qgs)]
        )

        root = project.layerTreeRoot()
        assert root is not None
        embedded = root.findGroup("basemap")
        assert embedded is not None
        assert feedback.progress() == pytest.approx(100.0)


class TestLayerConfiguration:
    def test_applies_qml_style_and_respects_store_metadata(
        self, tmp_path: Path, sample_gpkg: Path
    ) -> None:
        qml_path = tmp_path / "countries.qml"
        styled_template = QgsVectorLayer("Point?crs=epsg:4326", "tpl", "memory")
        styled_template.setOpacity(0.35)
        _msg, saved = styled_template.saveNamedStyle(str(qml_path))
        assert saved

        node = _vector_node(
            "countries",
            GpkgSource(type="gpkg", path=sample_gpkg, table="countries"),
            style_file=qml_path,
        )

        project_no_meta, _ = _load_into_project([node], store_metadata=False)
        layer_no_meta = project_no_meta.mapLayersByName("countries")[0]
        assert layer_no_meta.opacity() == pytest.approx(0.35)
        assert layer_no_meta.customProperty(LAYER_STYLE_FILE_PROPERTY) is None

        project_with_meta, _ = _load_into_project([node], store_metadata=True)
        layer_with_meta = project_with_meta.mapLayersByName("countries")[0]
        assert layer_with_meta.customProperty(LAYER_STYLE_FILE_PROPERTY) == str(
            qml_path
        )

    def test_applies_scale_visibility_and_registers_map_themes(
        self, sample_gpkg: Path
    ) -> None:
        tree: LayerTree = [
            _vector_node(
                "countries",
                GpkgSource(type="gpkg", path=sample_gpkg, table="countries"),
                scale=Scale(min=500_000, max=10_000),
                map_themes=["overview", "full"],
            ),
            _vector_node(
                "rivers",
                GpkgSource(type="gpkg", path=sample_gpkg, table="rivers"),
                map_themes=["full"],
            ),
        ]

        project, _ = _load_into_project(tree)

        countries = project.mapLayersByName("countries")[0]
        assert countries.hasScaleBasedVisibility() is True
        assert countries.minimumScale() == 500_000
        assert countries.maximumScale() == 10_000

        theme_collection = project.mapThemeCollection()
        assert theme_collection is not None
        assert set(theme_collection.mapThemes()) == {"overview", "full"}
        assert theme_collection.mapThemeVisibleLayers("overview") == [countries]
        assert len(theme_collection.mapThemeVisibleLayers("full")) == 2

    def test_constructs_postgis_uri_from_source(self, mocker: MockerFixture) -> None:
        captured: dict[str, str] = {}

        def fake_vector_layer(
            path: str,
            baseName: str,  # noqa: N803
            providerLib: str,  # noqa: N803
        ) -> QgsVectorLayer:
            captured["path"] = path
            captured["provider"] = providerLib
            return QgsVectorLayer("Point?crs=epsg:4326", baseName, "memory")

        mocker.patch(
            "qgis_project_configurator.layer_manager.QgsVectorLayer",
            side_effect=fake_vector_layer,
        )

        node = _vector_node(
            "roads",
            PostgisSource(
                type="postgis",
                service="prod_db",
                schema="infra",
                geom_column="geom",
                table="roads",
            ),
        )
        project, _ = _load_into_project([node])

        assert len(project.mapLayersByName("roads")) == 1
        assert captured["provider"] == "postgres"
        assert "service='prod_db'" in captured["path"]
        assert 'table="infra"."roads" (geom)' in captured["path"]


class TestErrorAndCancellationHandling:
    def test_reports_error_when_layer_source_is_invalid(
        self, sample_gpkg: Path
    ) -> None:
        node = _vector_node(
            "broken",
            GpkgSource(type="gpkg", path=sample_gpkg, table="nonexistent_table"),
        )

        _, feedback = _load_into_project([node])

        assert any("Invalid layer" in err for err in feedback.errors)

    def test_stops_loading_when_feedback_is_canceled(self, sample_gpkg: Path) -> None:
        feedback = RecordingFeedback()
        feedback.cancel()

        node = _vector_node(
            "countries",
            GpkgSource(type="gpkg", path=sample_gpkg, table="countries"),
        )
        project, _ = _load_into_project([node], feedback=feedback)

        assert project.mapLayers() == {}
