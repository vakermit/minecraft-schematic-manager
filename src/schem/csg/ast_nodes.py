"""AST node types for the CSG DSL."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Union


@dataclass
class Modifier:
    """A pipe modifier applied to a shape or operation."""

    name: str  # hollow, translate, rotate, mirror, replace
    args: list[str] = field(default_factory=list)
    line: int = 0
    col: int = 0


@dataclass
class PrimitiveNode:
    """A shape primitive: cube, sphere, cylinder, etc."""

    shape: str
    block: str
    args: list[int] = field(default_factory=list)
    modifiers: list[Modifier] = field(default_factory=list)
    line: int = 0
    col: int = 0


@dataclass
class BooleanOpNode:
    """A boolean operation (union, difference, intersection) with children."""

    operation: str  # union, difference, intersection
    children: list[ASTNode] = field(default_factory=list)
    modifiers: list[Modifier] = field(default_factory=list)
    line: int = 0
    col: int = 0


@dataclass
class LetNode:
    """A variable binding: let name = expression."""

    name: str
    value: ASTNode | None = None  # None means the body is a block
    body: list[ASTNode] = field(default_factory=list)
    line: int = 0
    col: int = 0


@dataclass
class UseNode:
    """A variable reference: use name [| modifiers]."""

    name: str
    modifiers: list[Modifier] = field(default_factory=list)
    line: int = 0
    col: int = 0


@dataclass
class RepeatNode:
    """A repeat loop: repeat count axis spacing."""

    count: int
    axis: str  # x, y, z
    spacing: int
    body: list[ASTNode] = field(default_factory=list)
    modifiers: list[Modifier] = field(default_factory=list)
    line: int = 0
    col: int = 0


# Union type for all AST nodes
ASTNode = Union[PrimitiveNode, BooleanOpNode, LetNode, UseNode, RepeatNode]
