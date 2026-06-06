"""Recursive descent parser for the CSG DSL."""

from __future__ import annotations

from .ast_nodes import (
    ASTNode,
    BooleanOpNode,
    LetNode,
    Modifier,
    PrimitiveNode,
    RepeatNode,
    UseNode,
)
from .lexer import Token, TokenType


class ParseError(Exception):
    """Raised when the parser encounters invalid syntax."""

    def __init__(self, message: str, line: int, col: int) -> None:
        self.line = line
        self.col = col
        super().__init__(f"{message} at line {line}, col {col}")


BOOLEAN_OPS = {"union", "difference", "intersection"}
PRIMITIVES = {"cube", "sphere", "cylinder", "pyramid", "dome", "wall", "floor"}
MODIFIERS = {"hollow", "translate", "rotate", "mirror", "replace"}
KEYWORDS = {"let", "use", "repeat"} | BOOLEAN_OPS | PRIMITIVES


class Parser:
    """Recursive descent parser for CSG source tokens."""

    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.pos = 0

    def peek(self) -> Token:
        """Look at the current token without consuming it."""
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return Token(TokenType.EOF, "", 0, 0)

    def advance(self) -> Token:
        """Consume and return the current token."""
        token = self.peek()
        self.pos += 1
        return token

    def expect(self, token_type: TokenType) -> Token:
        """Consume and return a token of the expected type, or raise ParseError."""
        token = self.peek()
        if token.type != token_type:
            raise ParseError(
                f"Expected {token_type.name}, got {token.type.name} ({token.value!r})",
                token.line,
                token.col,
            )
        return self.advance()

    def skip_newlines(self) -> None:
        """Skip NEWLINE tokens."""
        while self.peek().type == TokenType.NEWLINE:
            self.advance()

    def parse(self) -> list[ASTNode]:
        """Parse the entire token stream into a list of top-level AST nodes."""
        nodes: list[ASTNode] = []
        self.skip_newlines()

        while self.peek().type != TokenType.EOF:
            node = self.parse_statement()
            if node is not None:
                nodes.append(node)
            self.skip_newlines()

        return nodes

    def parse_statement(self) -> ASTNode | None:
        """Parse a single statement."""
        token = self.peek()

        if token.type == TokenType.NEWLINE:
            self.advance()
            return None

        if token.type != TokenType.IDENTIFIER:
            raise ParseError(
                f"Expected statement, got {token.type.name} ({token.value!r})",
                token.line,
                token.col,
            )

        if token.value == "let":
            return self.parse_let()
        elif token.value == "use":
            return self.parse_use()
        elif token.value == "repeat":
            return self.parse_repeat()
        elif token.value in BOOLEAN_OPS:
            return self.parse_boolean_op()
        else:
            return self.parse_primitive()

    def parse_modifiers(self) -> list[Modifier]:
        """Parse a chain of modifiers (pipe-separated or inline keywords).

        Supports both:
          sphere stone_bricks 5 hollow | translate 3 0 0
          sphere stone_bricks 5 | hollow | translate 3 0 0
        """
        modifiers: list[Modifier] = []

        while True:
            if self.peek().type == TokenType.PIPE:
                self.advance()  # consume pipe
                name_token = self.expect(TokenType.IDENTIFIER)
            elif (
                self.peek().type == TokenType.IDENTIFIER
                and self.peek().value in MODIFIERS
            ):
                name_token = self.advance()
            else:
                break

            args: list[str] = []

            # Collect modifier arguments (numbers and identifiers before next pipe/newline/modifier)
            while self.peek().type in (TokenType.NUMBER, TokenType.IDENTIFIER):
                if self.peek().value in KEYWORDS or self.peek().value in MODIFIERS:
                    break
                args.append(self.advance().value)

            modifiers.append(
                Modifier(
                    name=name_token.value,
                    args=args,
                    line=name_token.line,
                    col=name_token.col,
                )
            )

        return modifiers

    def parse_primitive(self) -> PrimitiveNode:
        """Parse a primitive shape statement."""
        shape_token = self.advance()  # shape name
        shape = shape_token.value

        # Next token should be the block type
        block_token = self.expect(TokenType.IDENTIFIER)
        block = block_token.value

        # Collect numeric arguments
        args: list[int] = []
        while self.peek().type == TokenType.NUMBER:
            args.append(int(self.advance().value))

        # Parse modifiers
        modifiers = self.parse_modifiers()

        # Consume trailing newline
        if self.peek().type == TokenType.NEWLINE:
            self.advance()

        return PrimitiveNode(
            shape=shape,
            block=block,
            args=args,
            modifiers=modifiers,
            line=shape_token.line,
            col=shape_token.col,
        )

    def parse_boolean_op(self) -> BooleanOpNode:
        """Parse a boolean operation with indented children."""
        op_token = self.advance()
        operation = op_token.value

        # Parse optional modifiers on the same line
        modifiers = self.parse_modifiers()

        # Consume newline
        if self.peek().type == TokenType.NEWLINE:
            self.advance()

        # Parse indented children
        children = self.parse_block()

        return BooleanOpNode(
            operation=operation,
            children=children,
            modifiers=modifiers,
            line=op_token.line,
            col=op_token.col,
        )

    def parse_let(self) -> LetNode:
        """Parse a let binding."""
        let_token = self.advance()  # consume 'let'
        name_token = self.expect(TokenType.IDENTIFIER)
        name = name_token.value

        self.expect(TokenType.EQUALS)

        # Check if there's an inline value or a block body
        if self.peek().type == TokenType.NEWLINE:
            # Block body
            self.advance()  # consume newline
            body = self.parse_block()
            return LetNode(
                name=name,
                value=None,
                body=body,
                line=let_token.line,
                col=let_token.col,
            )
        else:
            # Inline value (a single primitive/expression on same line)
            value = self.parse_statement()
            return LetNode(
                name=name,
                value=value,
                body=[],
                line=let_token.line,
                col=let_token.col,
            )

    def parse_use(self) -> UseNode:
        """Parse a use statement."""
        use_token = self.advance()  # consume 'use'
        name_token = self.expect(TokenType.IDENTIFIER)
        name = name_token.value

        modifiers = self.parse_modifiers()

        if self.peek().type == TokenType.NEWLINE:
            self.advance()

        return UseNode(
            name=name,
            modifiers=modifiers,
            line=use_token.line,
            col=use_token.col,
        )

    def parse_repeat(self) -> RepeatNode:
        """Parse a repeat loop."""
        repeat_token = self.advance()  # consume 'repeat'

        count_token = self.expect(TokenType.NUMBER)
        count = int(count_token.value)

        axis_token = self.expect(TokenType.IDENTIFIER)
        axis = axis_token.value
        if axis not in ("x", "y", "z"):
            raise ParseError(
                f"Repeat axis must be 'x', 'y', or 'z', got '{axis}'",
                axis_token.line,
                axis_token.col,
            )

        spacing_token = self.expect(TokenType.NUMBER)
        spacing = int(spacing_token.value)

        # Parse optional modifiers
        modifiers = self.parse_modifiers()

        # Consume newline
        if self.peek().type == TokenType.NEWLINE:
            self.advance()

        # Parse block body
        body = self.parse_block()

        return RepeatNode(
            count=count,
            axis=axis,
            spacing=spacing,
            body=body,
            modifiers=modifiers,
            line=repeat_token.line,
            col=repeat_token.col,
        )

    def parse_block(self) -> list[ASTNode]:
        """Parse an indented block of statements."""
        children: list[ASTNode] = []

        self.skip_newlines()

        if self.peek().type != TokenType.INDENT:
            return children

        self.advance()  # consume INDENT
        self.skip_newlines()

        while self.peek().type not in (TokenType.DEDENT, TokenType.EOF):
            node = self.parse_statement()
            if node is not None:
                children.append(node)
            self.skip_newlines()

        if self.peek().type == TokenType.DEDENT:
            self.advance()  # consume DEDENT

        return children


def parse(tokens: list[Token]) -> list[ASTNode]:
    """Parse a list of tokens into an AST."""
    parser = Parser(tokens)
    return parser.parse()
