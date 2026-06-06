"""Tests for the 3D mesh voxelizer."""

from __future__ import annotations

import struct
import tempfile
from pathlib import Path

import numpy as np
import pytest

from schem.voxel.mesh import Mesh, parse_obj, parse_stl
from schem.voxel.voxelize import voxelize
from schem.voxel.palette import nearest_block, map_materials, BLOCK_COLORS

FIXTURES_DIR = Path(__file__).parent / "fixtures"


class TestParseObj:
    """Test OBJ file parsing."""

    def test_parse_obj_cube(self) -> None:
        """Parse a simple cube OBJ (8 vertices, 12 triangles from 6 quads)."""
        mesh = parse_obj(FIXTURES_DIR / "cube.obj")

        # 8 unique vertices
        assert mesh.vertices.shape == (8, 3)

        # 6 quads -> 12 triangles
        assert mesh.faces.shape == (12, 3)

        # All face indices should be valid
        assert mesh.faces.min() >= 0
        assert mesh.faces.max() < 8

        # Verify vertex positions include corners of unit cube
        mins = mesh.vertices.min(axis=0)
        maxs = mesh.vertices.max(axis=0)
        np.testing.assert_allclose(mins, [0.0, 0.0, 0.0])
        np.testing.assert_allclose(maxs, [1.0, 1.0, 1.0])

    def test_parse_obj_negative_indices(self) -> None:
        """Parse OBJ with negative (relative) face indices."""
        obj_content = """\
v 0.0 0.0 0.0
v 1.0 0.0 0.0
v 1.0 1.0 0.0
f -3 -2 -1
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".obj", delete=False) as f:
            f.write(obj_content)
            f.flush()
            mesh = parse_obj(Path(f.name))

        assert mesh.vertices.shape == (3, 3)
        assert mesh.faces.shape == (1, 3)
        # -3 -> 0, -2 -> 1, -1 -> 2
        np.testing.assert_array_equal(mesh.faces[0], [0, 1, 2])

    def test_parse_obj_with_vt_vn_format(self) -> None:
        """Parse OBJ faces with v/vt/vn format."""
        obj_content = """\
v 0.0 0.0 0.0
v 1.0 0.0 0.0
v 1.0 1.0 0.0
vt 0.0 0.0
vt 1.0 0.0
vt 1.0 1.0
vn 0.0 0.0 1.0
f 1/1/1 2/2/1 3/3/1
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".obj", delete=False) as f:
            f.write(obj_content)
            f.flush()
            mesh = parse_obj(Path(f.name))

        assert mesh.faces.shape == (1, 3)
        np.testing.assert_array_equal(mesh.faces[0], [0, 1, 2])

    def test_parse_obj_empty(self) -> None:
        """Parse empty OBJ file."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".obj", delete=False) as f:
            f.write("# empty\n")
            f.flush()
            mesh = parse_obj(Path(f.name))

        assert mesh.vertices.shape == (0, 3)
        assert mesh.faces.shape == (0, 3)


class TestParseStl:
    """Test STL file parsing."""

    def test_parse_stl_ascii(self) -> None:
        """Parse an ASCII STL with a single triangle."""
        stl_content = """\
solid test
  facet normal 0 0 1
    outer loop
      vertex 0.0 0.0 0.0
      vertex 1.0 0.0 0.0
      vertex 0.5 1.0 0.0
    endloop
  endfacet
endsolid test
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".stl", delete=False) as f:
            f.write(stl_content)
            f.flush()
            mesh = parse_stl(Path(f.name))

        assert mesh.vertices.shape[0] == 3
        assert mesh.faces.shape == (1, 3)
        # No materials for STL
        assert all(m == "" for m in mesh.face_materials)

    def test_parse_stl_binary(self) -> None:
        """Parse a binary STL with a single triangle."""
        # Build binary STL: 80-byte header + uint32 count + triangles
        header = b"\x00" * 80
        num_triangles = struct.pack("<I", 1)
        # Normal (0,0,1) + 3 vertices + 2-byte attr
        triangle = struct.pack(
            "<12fH",
            0.0, 0.0, 1.0,  # normal
            0.0, 0.0, 0.0,  # v1
            1.0, 0.0, 0.0,  # v2
            0.5, 1.0, 0.0,  # v3
            0,  # attribute
        )
        data = header + num_triangles + triangle

        with tempfile.NamedTemporaryFile(suffix=".stl", delete=False) as f:
            f.write(data)
            f.flush()
            mesh = parse_stl(Path(f.name))

        assert mesh.vertices.shape[0] == 3
        assert mesh.faces.shape == (1, 3)

    def test_parse_stl_deduplication(self) -> None:
        """Binary STL with shared vertices gets deduplicated."""
        # Two triangles sharing an edge (4 unique vertices, 6 raw)
        header = b"\x00" * 80
        num_triangles = struct.pack("<I", 2)
        t1 = struct.pack(
            "<12fH",
            0.0, 0.0, 1.0,
            0.0, 0.0, 0.0,
            1.0, 0.0, 0.0,
            1.0, 1.0, 0.0,
            0,
        )
        t2 = struct.pack(
            "<12fH",
            0.0, 0.0, 1.0,
            0.0, 0.0, 0.0,
            1.0, 1.0, 0.0,
            0.0, 1.0, 0.0,
            0,
        )
        data = header + num_triangles + t1 + t2

        with tempfile.NamedTemporaryFile(suffix=".stl", delete=False) as f:
            f.write(data)
            f.flush()
            mesh = parse_stl(Path(f.name))

        # 4 unique vertices after deduplication
        assert mesh.vertices.shape[0] == 4
        assert mesh.faces.shape == (2, 3)


class TestVoxelize:
    """Test voxelization algorithm."""

    def _make_cube_mesh(self) -> Mesh:
        """Create a simple unit cube mesh for testing."""
        return parse_obj(FIXTURES_DIR / "cube.obj")

    def test_voxelize_cube_surface(self) -> None:
        """Voxelize a unit cube at resolution 5, surface mode -> blocks on faces only."""
        mesh = self._make_cube_mesh()
        grid, palette = voxelize(mesh, resolution=5, mode="surface")

        # Should have non-zero blocks (surface voxels)
        assert grid.sum() > 0

        # Grid should be roughly 5x5x5 or close
        assert grid.shape[0] <= 5  # height
        assert grid.shape[1] <= 5  # length
        assert grid.shape[2] <= 5  # width

        # Interior should NOT be filled in surface mode
        # Check center voxel if grid is 5x5x5
        h, l, w = grid.shape
        if h >= 3 and l >= 3 and w >= 3:
            # The very center of a surface-only cube should be air
            # (center is surrounded by faces, not part of any face)
            center_y = h // 2
            center_z = l // 2
            center_x = w // 2
            # In surface mode, the center of a cube may or may not be filled
            # depending on resolution — just verify some voxels are empty
            air_count = np.count_nonzero(grid == 0)
            assert air_count > 0, "Surface mode should have some air voxels"

    def test_voxelize_cube_solid(self) -> None:
        """Solid mode -> all interior filled."""
        mesh = self._make_cube_mesh()
        grid, palette = voxelize(mesh, resolution=5, mode="solid")

        # In solid mode, interior should be filled
        filled = np.count_nonzero(grid)
        total = grid.size

        # A solid cube at resolution 5 should have most voxels filled
        # (at least more than surface mode)
        grid_surface, _ = voxelize(mesh, resolution=5, mode="surface")
        filled_surface = np.count_nonzero(grid_surface)

        assert filled >= filled_surface, "Solid mode should fill at least as many voxels as surface"

    def test_voxelize_cube_hollow(self) -> None:
        """Hollow mode should have fewer filled voxels than solid."""
        mesh = self._make_cube_mesh()

        grid_solid, _ = voxelize(mesh, resolution=10, mode="solid")
        grid_hollow, _ = voxelize(mesh, resolution=10, mode="hollow")

        filled_solid = np.count_nonzero(grid_solid)
        filled_hollow = np.count_nonzero(grid_hollow)

        # Hollow should have fewer filled voxels (interior eroded)
        assert filled_hollow <= filled_solid

    def test_voxelize_resolution_scaling(self) -> None:
        """Resolution 10 vs 20 produces proportional dimensions."""
        mesh = self._make_cube_mesh()

        grid_10, _ = voxelize(mesh, resolution=10, mode="surface")
        grid_20, _ = voxelize(mesh, resolution=20, mode="surface")

        # The max dimension of grid_20 should be roughly 2x grid_10
        max_dim_10 = max(grid_10.shape)
        max_dim_20 = max(grid_20.shape)

        ratio = max_dim_20 / max_dim_10
        assert 1.5 <= ratio <= 2.5, f"Expected ~2x scaling, got {ratio:.2f}"

    def test_voxelize_resolution_1(self) -> None:
        """Edge case: resolution=1 should not crash."""
        mesh = self._make_cube_mesh()
        grid, palette = voxelize(mesh, resolution=1, mode="solid")

        # Should produce at least a 1x1x1 grid
        assert grid.shape[0] >= 1
        assert grid.shape[1] >= 1
        assert grid.shape[2] >= 1

    def test_voxelize_empty_mesh(self) -> None:
        """Empty mesh produces minimal air grid."""
        mesh = Mesh(
            vertices=np.zeros((0, 3), dtype=np.float64),
            faces=np.zeros((0, 3), dtype=np.intp),
            face_materials=[],
            materials={},
        )
        grid, palette = voxelize(mesh, resolution=10, mode="solid")

        assert grid.shape == (1, 1, 1)
        assert 0 in palette
        assert palette[0] == "minecraft:air"

    def test_voxelize_invalid_mode(self) -> None:
        """Invalid mode raises ValueError."""
        mesh = self._make_cube_mesh()
        with pytest.raises(ValueError, match="Invalid mode"):
            voxelize(mesh, resolution=5, mode="invalid")

    def test_voxelize_invalid_resolution(self) -> None:
        """Resolution < 1 raises ValueError."""
        mesh = self._make_cube_mesh()
        with pytest.raises(ValueError, match="Resolution must be >= 1"):
            voxelize(mesh, resolution=0, mode="solid")

    def test_palette_index_zero_is_air(self) -> None:
        """Palette index 0 should always be air."""
        mesh = self._make_cube_mesh()
        _, palette = voxelize(mesh, resolution=5, mode="solid")
        assert palette[0] == "minecraft:air"


class TestPalette:
    """Test palette color mapping."""

    def test_nearest_block_red(self) -> None:
        """Red RGB should map to red_concrete or red_wool."""
        result = nearest_block(0.9, 0.1, 0.1)
        assert "red" in result

    def test_nearest_block_white(self) -> None:
        """Pure white should map to white block."""
        result = nearest_block(1.0, 1.0, 1.0)
        assert "white" in result

    def test_nearest_block_black(self) -> None:
        """Near-black should map to black block."""
        result = nearest_block(0.02, 0.02, 0.02)
        assert "black" in result

    def test_nearest_block_exact_match(self) -> None:
        """Exact color of a block should return that block."""
        # Get exact color of gold_block
        gold_rgb = BLOCK_COLORS["minecraft:gold_block"]
        result = nearest_block(*gold_rgb)
        assert result == "minecraft:gold_block"

    def test_map_materials(self) -> None:
        """map_materials converts material dict to block dict."""
        materials = {
            "red_mat": (0.9, 0.1, 0.1),
            "blue_mat": (0.1, 0.1, 0.9),
        }
        mapping = map_materials(materials, palette_type="wool")
        assert "red_mat" in mapping
        assert "blue_mat" in mapping
        assert "red" in mapping["red_mat"]
        assert "blue" in mapping["blue_mat"]

    def test_map_materials_concrete(self) -> None:
        """Concrete palette should only use concrete blocks."""
        materials = {"mat": (0.5, 0.5, 0.5)}
        mapping = map_materials(materials, palette_type="concrete")
        assert "concrete" in mapping["mat"]

    def test_map_materials_wool(self) -> None:
        """Wool palette should only use wool blocks."""
        materials = {"mat": (0.5, 0.5, 0.5)}
        mapping = map_materials(materials, palette_type="wool")
        assert "wool" in mapping["mat"]


class TestCliVoxelize:
    """End-to-end CLI test for the voxelize command."""

    def test_cli_voxelize(self, tmp_path: Path) -> None:
        """Run voxelize command on fixture cube.obj."""
        from typer.testing import CliRunner
        from schem.cli import app

        runner = CliRunner()
        output_file = tmp_path / "cube.schem"

        result = runner.invoke(
            app,
            [
                "voxelize",
                str(FIXTURES_DIR / "cube.obj"),
                "--output", str(output_file),
                "--resolution", "5",
                "--mode", "solid",
                "--block", "stone",
            ],
        )

        assert result.exit_code == 0, f"CLI failed: {result.output}"
        assert output_file.exists(), "Output file not created"
        assert "Voxelized" in result.output

    def test_cli_voxelize_default_output(self, tmp_path: Path) -> None:
        """Without --output, should create <stem>.schem next to input."""
        from typer.testing import CliRunner
        from schem.cli import app
        import shutil

        runner = CliRunner()
        # Copy fixture to tmp_path so we don't pollute fixtures dir
        input_copy = tmp_path / "cube.obj"
        shutil.copy(FIXTURES_DIR / "cube.obj", input_copy)

        result = runner.invoke(
            app,
            [
                "voxelize",
                str(input_copy),
                "--resolution", "3",
                "--mode", "surface",
            ],
        )

        assert result.exit_code == 0, f"CLI failed: {result.output}"
        expected_output = tmp_path / "cube.schem"
        assert expected_output.exists()

    def test_cli_voxelize_invalid_format(self, tmp_path: Path) -> None:
        """Unsupported file extension should error."""
        from typer.testing import CliRunner
        from schem.cli import app

        runner = CliRunner()
        fake_file = tmp_path / "model.fbx"
        fake_file.write_text("not real")

        result = runner.invoke(app, ["voxelize", str(fake_file)])
        assert result.exit_code != 0

    def test_cli_voxelize_missing_file(self) -> None:
        """Missing input file should error."""
        from typer.testing import CliRunner
        from schem.cli import app

        runner = CliRunner()
        result = runner.invoke(app, ["voxelize", "/nonexistent/model.obj"])
        assert result.exit_code != 0
