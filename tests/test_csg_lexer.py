"""Tests for the CSG lexer."""

from __future__ import annotations

import pytest

from schem.csg.lexer import LexerError, Token, TokenType, tokenize


class TestLexerBasics:
    def test_empty_source(self) -> None:
        tokens = tokenize("")
        assert len(tokens) == 1
        assert tokens[0].type == TokenType.EOF

    def test_comment_only(self) -> None:
        tokens = tokenize("# this is a comment")
        assert tokens == [Token(TokenType.EOF, "", 2, 1)]

    def test_simple_identifier(self) -> None:
        tokens = tokenize("cube")
        assert tokens[0].type == TokenType.IDENTIFIER
        assert tokens[0].value == "cube"

    def test_number(self) -> None:
        tokens = tokenize("sphere stone 5")
        numbers = [t for t in tokens if t.type == TokenType.NUMBER]
        assert len(numbers) == 1
        assert numbers[0].value == "5"

    def test_negative_number(self) -> None:
        tokens = tokenize("translate -5 0 10")
        numbers = [t for t in tokens if t.type == TokenType.NUMBER]
        assert numbers[0].value == "-5"

    def test_pipe(self) -> None:
        tokens = tokenize("sphere stone 5 | hollow 2")
        pipes = [t for t in tokens if t.type == TokenType.PIPE]
        assert len(pipes) == 1

    def test_equals(self) -> None:
        tokens = tokenize("let x =")
        equals = [t for t in tokens if t.type == TokenType.EQUALS]
        assert len(equals) == 1

    def test_block_state_with_properties(self) -> None:
        tokens = tokenize("cube minecraft:stone[facing=north]")
        idents = [t for t in tokens if t.type == TokenType.IDENTIFIER]
        assert any("facing=north" in t.value for t in idents)


class TestLexerIndentation:
    def test_indent(self) -> None:
        source = "union\n    cube stone 3 3 3"
        tokens = tokenize(source)
        types = [t.type for t in tokens]
        assert TokenType.INDENT in types

    def test_dedent(self) -> None:
        source = "union\n    cube stone 3 3 3\nsphere stone 5"
        tokens = tokenize(source)
        types = [t.type for t in tokens]
        assert TokenType.DEDENT in types

    def test_nested_indent(self) -> None:
        source = "union\n    difference\n        cube stone 3 3 3\n        sphere stone 2"
        tokens = tokenize(source)
        indent_count = sum(1 for t in tokens if t.type == TokenType.INDENT)
        assert indent_count == 2

    def test_bad_indentation_raises(self) -> None:
        source = "union\n  cube stone 3 3 3"  # 2 spaces, not 4
        with pytest.raises(LexerError, match="multiple of 4"):
            tokenize(source)

    def test_multiple_dedents(self) -> None:
        source = "union\n    difference\n        cube stone 3 3 3\nsphere stone 5"
        tokens = tokenize(source)
        dedent_count = sum(1 for t in tokens if t.type == TokenType.DEDENT)
        assert dedent_count == 2


class TestLexerComments:
    def test_inline_comment_ignored(self) -> None:
        tokens = tokenize("cube stone 3 3 3  # a cube")
        # Should not contain any token with "#"
        for t in tokens:
            assert "#" not in t.value

    def test_full_line_comment_skipped(self) -> None:
        source = "# comment\ncube stone 3 3 3"
        tokens = tokenize(source)
        idents = [t for t in tokens if t.type == TokenType.IDENTIFIER]
        assert idents[0].value == "cube"
