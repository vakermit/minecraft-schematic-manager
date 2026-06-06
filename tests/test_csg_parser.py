"""Tests for the CSG parser."""

from __future__ import annotations

import pytest

from schem.csg.ast_nodes import (
    BooleanOpNode,
    LetNode,
    PrimitiveNode,
    RepeatNode,
    UseNode,
)
from schem.csg.lexer import tokenize
from schem.csg.parser import ParseError, parse


def parse_source(source: str):
    """Helper to tokenize and parse in one step."""
    tokens = tokenize(source)
    return parse(tokens)


class TestParsePrimitives:
    def test_simple_cube(self) -> None:
        nodes = parse_source("cube stone 3 3 3")
        assert len(nodes) == 1
        node = nodes[0]
        assert isinstance(node, PrimitiveNode)
        assert node.shape == "cube"
        assert node.block == "stone"
        assert node.args == [3, 3, 3]

    def test_sphere_with_namespace(self) -> None:
        nodes = parse_source("sphere minecraft:stone_bricks 5 5 5")
        node = nodes[0]
        assert isinstance(node, PrimitiveNode)
        assert node.block == "minecraft:stone_bricks"
        assert node.args == [5, 5, 5]

    def test_primitive_with_modifier(self) -> None:
        nodes = parse_source("sphere stone 5 | hollow 2")
        node = nodes[0]
        assert isinstance(node, PrimitiveNode)
        assert len(node.modifiers) == 1
        assert node.modifiers[0].name == "hollow"
        assert node.modifiers[0].args == ["2"]

    def test_chained_modifiers(self) -> None:
        nodes = parse_source("sphere stone 5 | hollow 2 | translate 10 0 10")
        node = nodes[0]
        assert isinstance(node, PrimitiveNode)
        assert len(node.modifiers) == 2
        assert node.modifiers[0].name == "hollow"
        assert node.modifiers[1].name == "translate"
        assert node.modifiers[1].args == ["10", "0", "10"]


class TestParseBooleanOps:
    def test_union(self) -> None:
        source = "union\n    cube stone 3 3 3\n    sphere stone 5"
        nodes = parse_source(source)
        assert len(nodes) == 1
        node = nodes[0]
        assert isinstance(node, BooleanOpNode)
        assert node.operation == "union"
        assert len(node.children) == 2

    def test_difference(self) -> None:
        source = "difference\n    sphere stone 8\n    sphere stone 6"
        nodes = parse_source(source)
        node = nodes[0]
        assert isinstance(node, BooleanOpNode)
        assert node.operation == "difference"
        assert len(node.children) == 2

    def test_intersection(self) -> None:
        source = "intersection\n    cube stone 5 5 5\n    sphere stone 4"
        nodes = parse_source(source)
        node = nodes[0]
        assert isinstance(node, BooleanOpNode)
        assert node.operation == "intersection"


class TestParseLet:
    def test_let_inline(self) -> None:
        source = "let col = cylinder stone 2 10"
        nodes = parse_source(source)
        assert len(nodes) == 1
        node = nodes[0]
        assert isinstance(node, LetNode)
        assert node.name == "col"
        assert isinstance(node.value, PrimitiveNode)

    def test_let_block(self) -> None:
        source = "let wall_section =\n    cube stone 10 5 1"
        nodes = parse_source(source)
        node = nodes[0]
        assert isinstance(node, LetNode)
        assert node.name == "wall_section"
        assert len(node.body) == 1


class TestParseUse:
    def test_use_simple(self) -> None:
        source = "let col = cylinder stone 2 10\nuse col"
        nodes = parse_source(source)
        assert len(nodes) == 2
        assert isinstance(nodes[1], UseNode)
        assert nodes[1].name == "col"

    def test_use_with_modifier(self) -> None:
        source = "let col = cylinder stone 2 10\nuse col | translate 10 0 0"
        nodes = parse_source(source)
        use_node = nodes[1]
        assert isinstance(use_node, UseNode)
        assert len(use_node.modifiers) == 1
        assert use_node.modifiers[0].name == "translate"


class TestParseRepeat:
    def test_repeat(self) -> None:
        source = "repeat 4 x 5\n    cylinder stone 1 8"
        nodes = parse_source(source)
        assert len(nodes) == 1
        node = nodes[0]
        assert isinstance(node, RepeatNode)
        assert node.count == 4
        assert node.axis == "x"
        assert node.spacing == 5
        assert len(node.body) == 1

    def test_repeat_invalid_axis_raises(self) -> None:
        source = "repeat 4 w 5\n    cube stone 3 3 3"
        with pytest.raises(ParseError, match="axis must be"):
            parse_source(source)
