"""Tests for the CSG compiler."""

from __future__ import annotations

import pytest

from schem.csg.compiler import CompileError, compile_csg
from schem.core.schematic import Schematic


class TestCompilerPrimitives:
    def test_cube_creates_schematic(self) -> None:
        source = "cube stone 3 3 3"
        result = compile_csg(source)
        assert isinstance(result, Schematic)
        assert result.width == 3
        assert result.height == 3
        assert result.length == 3
        # All blocks should be stone (palette index for stone)
        stone_count = sum(1 for b in result.blocks if b != 0)
        assert stone_count == 27

    def test_sphere_radius_2(self) -> None:
        source = "sphere stone 2"
        result = compile_csg(source)
        # Sphere with radius 2 centered at origin spans -2..2 in each axis
        assert result.width == 5
        assert result.height == 5
        assert result.length == 5
        # Count filled blocks
        stone_count = sum(1 for b in result.blocks if b != 0)
        # A discrete sphere of radius 2 should have roughly (4/3)*pi*8 ~ 33 blocks
        assert 20 < stone_count < 40

    def test_cylinder(self) -> None:
        source = "cylinder stone 2 5"
        result = compile_csg(source)
        assert result.height == 5
        stone_count = sum(1 for b in result.blocks if b != 0)
        assert stone_count > 0

    def test_block_gets_namespace_prefix(self) -> None:
        source = "cube stone 2 2 2"
        result = compile_csg(source)
        assert "minecraft:stone" in result.palette.values()


class TestCompilerModifiers:
    def test_hollow(self) -> None:
        source = "sphere stone 5 | hollow 1"
        result = compile_csg(source)
        # Hollow sphere should have fewer blocks than solid
        solid = compile_csg("sphere stone 5")
        hollow_count = sum(1 for b in result.blocks if b != 0)
        solid_count = sum(1 for b in solid.blocks if b != 0)
        assert hollow_count < solid_count

    def test_translate(self) -> None:
        source = "cube stone 2 2 2 | translate 5 5 5"
        result = compile_csg(source)
        # Cube starts at origin 0,0,0 with size 2x2x2
        # After translate 5,5,5: positions are 5,5,5 to 6,6,6
        # Schematic normalizes to bounding box, so dimensions stay 2x2x2
        assert result.width == 2
        assert result.height == 2
        assert result.length == 2


class TestCompilerBooleanOps:
    def test_union(self) -> None:
        source = "union\n    cube stone 3 3 3\n    cube stone 0 0 0 2 2 4"
        result = compile_csg(source)
        # Union should cover both regions
        stone_count = sum(1 for b in result.blocks if b != 0)
        assert stone_count > 27  # More than just one 3x3x3 cube

    def test_difference(self) -> None:
        source = "difference\n    cube stone 5 5 5\n    cube stone 1 1 1 3 3 3"
        result = compile_csg(source)
        # Outer cube (5x5x5=125) minus inner cube (3x3x3=27) = ~98
        stone_count = sum(1 for b in result.blocks if b != 0)
        assert 90 <= stone_count <= 100

    def test_intersection(self) -> None:
        source = "intersection\n    cube stone 5 5 5\n    cube stone 2 2 2 6 6 6"
        result = compile_csg(source)
        # Intersection of (0-4) and (2-6) = (2-4) = 3x3x3 = 27
        stone_count = sum(1 for b in result.blocks if b != 0)
        assert stone_count == 27


class TestCompilerVariables:
    def test_let_and_use(self) -> None:
        source = "let col = cylinder stone 1 5\nuse col"
        result = compile_csg(source)
        assert result.height == 5

    def test_use_with_translate(self) -> None:
        source = "let col = cylinder stone 1 5\nuse col | translate 10 0 0"
        result = compile_csg(source)
        # Should still produce valid output
        assert result.height == 5

    def test_undefined_variable_raises(self) -> None:
        source = "use undefined_var"
        with pytest.raises(CompileError, match="Undefined variable"):
            compile_csg(source)


class TestCompilerRepeat:
    def test_repeat_creates_multiple(self) -> None:
        source = "repeat 3 x 5\n    cube stone 2 2 2"
        result = compile_csg(source)
        # 3 cubes spaced 5 apart on x: positions 0-1, 5-6, 10-11
        assert result.width == 12  # 0..11
        stone_count = sum(1 for b in result.blocks if b != 0)
        assert stone_count == 3 * 8  # 3 cubes of 2x2x2

    def test_repeat_y_axis(self) -> None:
        source = "repeat 4 y 3\n    cube stone 2 1 2"
        result = compile_csg(source)
        # 4 layers spaced 3 apart: y=0, y=3, y=6, y=9
        assert result.height == 10  # 0..9


class TestCompilerErrors:
    def test_bad_indentation(self) -> None:
        source = "union\n  cube stone 3 3 3"
        with pytest.raises(CompileError):
            compile_csg(source)

    def test_unknown_primitive(self) -> None:
        source = "hexagon stone 5"
        with pytest.raises((CompileError, ValueError)):
            compile_csg(source)
