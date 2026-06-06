"""Tests for the CLI interface."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from schem.cli import app

runner = CliRunner()


class TestCliInfo:
    def test_missing_file(self) -> None:
        result = runner.invoke(app, ["info", "/nonexistent/file.schem"])
        assert result.exit_code == 1
        assert "not found" in result.output.lower() or "Error" in result.output

    def test_no_args_shows_help(self) -> None:
        result = runner.invoke(app, [])
        # Typer exits with code 0 or 2 depending on version when showing help
        assert result.exit_code in (0, 2)
        assert "schem" in result.output.lower() or "Usage" in result.output


class TestCliConvert:
    def test_missing_input(self) -> None:
        result = runner.invoke(app, ["convert", "/nonexistent.schem", "/out.nbt"])
        assert result.exit_code == 1
        assert "not found" in result.output.lower() or "Error" in result.output


class TestCliCompile:
    def test_compile_missing_file(self) -> None:
        result = runner.invoke(app, ["compile", "/nonexistent.csg"])
        assert result.exit_code == 1

    def test_compile_wrong_extension(self, tmp_path) -> None:
        f = tmp_path / "test.txt"
        f.write_text("cube stone 3 3 3")
        result = runner.invoke(app, ["compile", str(f)])
        assert result.exit_code == 1
        assert ".csg" in result.output

    def test_compile_valid_csg(self, tmp_path) -> None:
        csg_file = tmp_path / "test.csg"
        csg_file.write_text("cube stone 3 3 3")
        out_file = tmp_path / "test.schem"
        result = runner.invoke(app, ["compile", str(csg_file), str(out_file)])
        assert result.exit_code == 0
        assert out_file.exists()
        assert "Compiled" in result.output

    def test_compile_syntax_error(self, tmp_path) -> None:
        csg_file = tmp_path / "bad.csg"
        csg_file.write_text("union\n  bad indent")
        result = runner.invoke(app, ["compile", str(csg_file)])
        assert result.exit_code == 1
