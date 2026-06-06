"""Indentation-based tokenizer for the CSG DSL."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto


class TokenType(Enum):
    """Token types for the CSG lexer."""

    INDENT = auto()
    DEDENT = auto()
    NEWLINE = auto()
    IDENTIFIER = auto()
    NUMBER = auto()
    PIPE = auto()
    EQUALS = auto()
    EOF = auto()


@dataclass
class Token:
    """A single lexer token."""

    type: TokenType
    value: str
    line: int
    col: int

    def __repr__(self) -> str:
        return f"Token({self.type.name}, {self.value!r}, L{self.line}:{self.col})"


class LexerError(Exception):
    """Raised when the lexer encounters invalid input."""

    def __init__(self, message: str, line: int, col: int) -> None:
        self.line = line
        self.col = col
        super().__init__(f"{message} at line {line}, col {col}")


def tokenize(source: str) -> list[Token]:
    """Tokenize CSG source code into a list of tokens.

    Uses 4-space indentation for nesting. Produces INDENT/DEDENT tokens
    similar to Python's tokenizer.
    """
    tokens: list[Token] = []
    indent_stack: list[int] = [0]
    lines = source.split("\n")

    for line_num, line in enumerate(lines, start=1):
        # Skip empty lines and comment-only lines
        stripped = line.lstrip()
        if not stripped or stripped.startswith("#"):
            continue

        # Calculate indentation level
        indent = len(line) - len(stripped)

        # Validate indentation is a multiple of 4
        if indent % 4 != 0:
            raise LexerError(
                f"Indentation must be a multiple of 4 spaces (got {indent})",
                line_num,
                1,
            )

        # Emit INDENT/DEDENT tokens
        if indent > indent_stack[-1]:
            indent_stack.append(indent)
            tokens.append(Token(TokenType.INDENT, "", line_num, 1))
        else:
            while indent < indent_stack[-1]:
                indent_stack.pop()
                tokens.append(Token(TokenType.DEDENT, "", line_num, 1))
            if indent != indent_stack[-1]:
                raise LexerError(
                    "Dedent does not match any outer indentation level",
                    line_num,
                    1,
                )

        # Tokenize the line content
        col = indent + 1
        i = 0
        chars = stripped

        while i < len(chars):
            ch = chars[i]

            # Skip inline comments
            if ch == "#":
                break

            # Skip whitespace
            if ch == " " or ch == "\t":
                i += 1
                col += 1
                continue

            # Pipe operator
            if ch == "|":
                tokens.append(Token(TokenType.PIPE, "|", line_num, col))
                i += 1
                col += 1
                continue

            # Equals sign
            if ch == "=":
                tokens.append(Token(TokenType.EQUALS, "=", line_num, col))
                i += 1
                col += 1
                continue

            # Negative number
            if ch == "-" and i + 1 < len(chars) and chars[i + 1].isdigit():
                start = i
                start_col = col
                i += 1
                col += 1
                while i < len(chars) and chars[i].isdigit():
                    i += 1
                    col += 1
                tokens.append(
                    Token(TokenType.NUMBER, chars[start:i], line_num, start_col)
                )
                continue

            # Numbers
            if ch.isdigit():
                start = i
                start_col = col
                while i < len(chars) and chars[i].isdigit():
                    i += 1
                    col += 1
                # Check for float
                if i < len(chars) and chars[i] == ".":
                    i += 1
                    col += 1
                    while i < len(chars) and chars[i].isdigit():
                        i += 1
                        col += 1
                tokens.append(
                    Token(TokenType.NUMBER, chars[start:i], line_num, start_col)
                )
                continue

            # Identifiers (include : and _ for namespace:name and snake_case)
            if ch.isalpha() or ch == "_":
                start = i
                start_col = col
                while i < len(chars) and (
                    chars[i].isalnum() or chars[i] in ("_", ":", "[", "]", ",", "=")
                ):
                    # Handle block state brackets: minecraft:stone[facing=north]
                    if chars[i] == "[":
                        # Consume until closing bracket
                        while i < len(chars) and chars[i] != "]":
                            i += 1
                            col += 1
                        if i < len(chars):
                            i += 1
                            col += 1
                        break
                    i += 1
                    col += 1
                tokens.append(
                    Token(TokenType.IDENTIFIER, chars[start:i], line_num, start_col)
                )
                continue

            raise LexerError(f"Unexpected character '{ch}'", line_num, col)

        # End of line
        tokens.append(Token(TokenType.NEWLINE, "\\n", line_num, col))

    # Emit remaining DEDENT tokens
    while len(indent_stack) > 1:
        indent_stack.pop()
        tokens.append(Token(TokenType.DEDENT, "", len(lines) + 1, 1))

    tokens.append(Token(TokenType.EOF, "", len(lines) + 1, 1))
    return tokens
