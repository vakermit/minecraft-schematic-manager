"""Tree-walk evaluator that compiles CSG AST nodes into a Schematic."""

from __future__ import annotations

from schem.core.schematic import Schematic
from .ast_nodes import (
    ASTNode,
    BooleanOpNode,
    LetNode,
    Modifier,
    PrimitiveNode,
    RepeatNode,
    UseNode,
)
from .modifiers import apply_modifier
from .operations import difference, intersection, union
from .primitives import generate_primitive


class CompileError(Exception):
    """Raised when the compiler encounters a semantic error."""

    def __init__(self, message: str, line: int = 0, col: int = 0) -> None:
        self.line = line
        self.col = col
        super().__init__(f"{message} at line {line}, col {col}")


class Environment:
    """Variable scope for the CSG evaluator."""

    def __init__(self, parent: Environment | None = None) -> None:
        self.parent = parent
        self.bindings: dict[str, list[ASTNode]] = {}

    def define(self, name: str, nodes: list[ASTNode]) -> None:
        self.bindings[name] = nodes

    def lookup(self, name: str) -> list[ASTNode]:
        if name in self.bindings:
            return self.bindings[name]
        if self.parent is not None:
            return self.parent.lookup(name)
        raise CompileError(f"Undefined variable: '{name}'")


class Compiler:
    """Evaluates a CSG AST into block positions with assigned materials."""

    def __init__(self) -> None:
        self.env = Environment()

    def compile(self, nodes: list[ASTNode]) -> Schematic:
        """Compile a list of AST nodes into a Schematic."""
        # Evaluate all nodes, collecting positioned blocks
        block_map: dict[tuple[int, int, int], str] = {}

        for node in nodes:
            result = self.eval_node(node)
            if result is not None:
                positions, block = result
                for pos in positions:
                    block_map[pos] = block

        return self._build_schematic(block_map)

    def eval_node(
        self, node: ASTNode
    ) -> tuple[set[tuple[int, int, int]], str] | None:
        """Evaluate a single AST node.

        Returns (positions, block_name) or None for definitions.
        """
        if isinstance(node, PrimitiveNode):
            return self._eval_primitive(node)
        elif isinstance(node, BooleanOpNode):
            return self._eval_boolean(node)
        elif isinstance(node, LetNode):
            self._eval_let(node)
            return None
        elif isinstance(node, UseNode):
            return self._eval_use(node)
        elif isinstance(node, RepeatNode):
            return self._eval_repeat(node)
        else:
            raise CompileError(f"Unknown node type: {type(node).__name__}")

    def _eval_primitive(
        self, node: PrimitiveNode
    ) -> tuple[set[tuple[int, int, int]], str]:
        """Evaluate a primitive shape node."""
        positions = generate_primitive(node.shape, node.args)
        block = self._resolve_block(node.block)

        # Apply modifiers
        block_map: dict[tuple[int, int, int], str] | None = None
        for mod in node.modifiers:
            positions, block_map = apply_modifier(
                mod.name, positions, mod.args, block, block_map
            )

        return positions, block

    def _eval_boolean(
        self, node: BooleanOpNode
    ) -> tuple[set[tuple[int, int, int]], str]:
        """Evaluate a boolean operation node."""
        if not node.children:
            raise CompileError(
                f"Boolean operation '{node.operation}' has no children",
                node.line,
                node.col,
            )

        # Evaluate all children
        child_results: list[tuple[set[tuple[int, int, int]], str]] = []
        for child in node.children:
            result = self.eval_node(child)
            if result is not None:
                child_results.append(result)

        if not child_results:
            raise CompileError(
                f"Boolean operation '{node.operation}' produced no results",
                node.line,
                node.col,
            )

        # Use the block from the first child
        block = child_results[0][1]

        # Apply the boolean operation
        if node.operation == "union":
            positions = union(*(r[0] for r in child_results))
        elif node.operation == "difference":
            positions = difference(
                child_results[0][0], *(r[0] for r in child_results[1:])
            )
        elif node.operation == "intersection":
            positions = intersection(*(r[0] for r in child_results))
        else:
            raise CompileError(
                f"Unknown boolean operation: '{node.operation}'",
                node.line,
                node.col,
            )

        # Apply modifiers to the result
        block_map: dict[tuple[int, int, int], str] | None = None
        for mod in node.modifiers:
            positions, block_map = apply_modifier(
                mod.name, positions, mod.args, block, block_map
            )

        return positions, block

    def _eval_let(self, node: LetNode) -> None:
        """Evaluate a let binding (stores in environment)."""
        if node.value is not None:
            self.env.define(node.name, [node.value])
        else:
            self.env.define(node.name, node.body)

    def _eval_use(
        self, node: UseNode
    ) -> tuple[set[tuple[int, int, int]], str]:
        """Evaluate a use reference."""
        bound_nodes = self.env.lookup(node.name)

        # Evaluate the bound nodes
        all_positions: set[tuple[int, int, int]] = set()
        block = "minecraft:air"

        for bound_node in bound_nodes:
            result = self.eval_node(bound_node)
            if result is not None:
                positions, blk = result
                all_positions |= positions
                block = blk

        # Apply modifiers
        block_map: dict[tuple[int, int, int], str] | None = None
        for mod in node.modifiers:
            all_positions, block_map = apply_modifier(
                mod.name, all_positions, mod.args, block, block_map
            )

        return all_positions, block

    def _eval_repeat(
        self, node: RepeatNode
    ) -> tuple[set[tuple[int, int, int]], str]:
        """Evaluate a repeat loop."""
        all_positions: set[tuple[int, int, int]] = set()
        block = "minecraft:air"

        for i in range(node.count):
            # Calculate offset for this iteration
            offset = i * node.spacing
            dx = offset if node.axis == "x" else 0
            dy = offset if node.axis == "y" else 0
            dz = offset if node.axis == "z" else 0

            for child in node.body:
                result = self.eval_node(child)
                if result is not None:
                    positions, blk = result
                    # Translate positions by the repeat offset
                    translated = {(x + dx, y + dy, z + dz) for x, y, z in positions}
                    all_positions |= translated
                    block = blk

        # Apply modifiers to the combined result
        block_map: dict[tuple[int, int, int], str] | None = None
        for mod in node.modifiers:
            all_positions, block_map = apply_modifier(
                mod.name, all_positions, mod.args, block, block_map
            )

        return all_positions, block

    def _resolve_block(self, block: str) -> str:
        """Resolve a block name, adding minecraft: prefix if needed."""
        if ":" not in block:
            return f"minecraft:{block}"
        return block

    def _build_schematic(
        self, block_map: dict[tuple[int, int, int], str]
    ) -> Schematic:
        """Convert a position-to-block mapping into a Schematic."""
        if not block_map:
            return Schematic(width=1, height=1, length=1, palette={0: "minecraft:air"})

        # Find bounding box
        all_positions = list(block_map.keys())
        min_x = min(p[0] for p in all_positions)
        min_y = min(p[1] for p in all_positions)
        min_z = min(p[2] for p in all_positions)
        max_x = max(p[0] for p in all_positions)
        max_y = max(p[1] for p in all_positions)
        max_z = max(p[2] for p in all_positions)

        width = max_x - min_x + 1
        height = max_y - min_y + 1
        length = max_z - min_z + 1

        # Build palette
        palette: dict[int, str] = {0: "minecraft:air"}
        block_to_id: dict[str, int] = {"minecraft:air": 0}

        for block_name in set(block_map.values()):
            if block_name not in block_to_id:
                new_id = len(block_to_id)
                block_to_id[block_name] = new_id
                palette[new_id] = block_name

        # Fill block array
        blocks = bytearray(width * height * length)
        for (x, y, z), block_name in block_map.items():
            # Normalize to origin
            nx = x - min_x
            ny = y - min_y
            nz = z - min_z
            idx = ny * length * width + nz * width + nx
            blocks[idx] = block_to_id[block_name]

        return Schematic(
            width=width,
            height=height,
            length=length,
            palette=palette,
            blocks=blocks,
        )


def compile_csg(source: str) -> Schematic:
    """Compile CSG source code into a Schematic.

    This is the main entry point for CSG compilation.
    """
    from .lexer import tokenize, LexerError
    from .parser import parse, ParseError

    try:
        tokens = tokenize(source)
    except LexerError as e:
        raise CompileError(str(e), e.line, e.col) from e

    try:
        ast_nodes = parse(tokens)
    except ParseError as e:
        raise CompileError(str(e), e.line, e.col) from e

    compiler = Compiler()
    return compiler.compile(ast_nodes)
