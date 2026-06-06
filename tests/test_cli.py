"""Tests for the CLI interface."""

from __future__ import annotations

import json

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


class TestCliPalette:
    def test_palette_command_text(self, tmp_path) -> None:
        """Verify text output has block names and counts."""
        # Create a test schematic via CSG compile
        csg_file = tmp_path / "test.csg"
        csg_file.write_text("cube stone 3 3 3")
        schem_file = tmp_path / "test.schem"
        runner.invoke(app, ["compile", str(csg_file), str(schem_file)])

        result = runner.invoke(app, ["palette", str(schem_file)])
        assert result.exit_code == 0
        assert "Block palette for" in result.output
        assert "minecraft:stone" in result.output
        assert "%" in result.output

    def test_palette_command_json(self, tmp_path) -> None:
        """Verify JSON output has expected keys and valid JSON."""
        csg_file = tmp_path / "test.csg"
        csg_file.write_text("cube stone 3 3 3")
        schem_file = tmp_path / "test.schem"
        runner.invoke(app, ["compile", str(csg_file), str(schem_file)])

        result = runner.invoke(app, ["palette", "--json", str(schem_file)])
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert "file" in data
        assert "format" in data
        assert "dimensions" in data
        assert "total_blocks" in data
        assert "palette_size" in data
        assert "blocks" in data
        assert isinstance(data["dimensions"], list)
        assert len(data["dimensions"]) == 3
        assert data["total_blocks"] > 0

    def test_palette_missing_file(self) -> None:
        result = runner.invoke(app, ["palette", "/nonexistent.schem"])
        assert result.exit_code == 1


class TestCliStack:
    def test_stack_command(self, tmp_path) -> None:
        """Basic stack command works."""
        csg_file = tmp_path / "test.csg"
        csg_file.write_text("cube stone 3 3 3")
        schem_file = tmp_path / "test.schem"
        runner.invoke(app, ["compile", str(csg_file), str(schem_file)])

        out_file = tmp_path / "stacked.schem"
        result = runner.invoke(app, ["stack", str(schem_file), "2", "y", "-o", str(out_file)])
        assert result.exit_code == 0
        assert "Stacked" in result.output
        assert out_file.exists()

    def test_stack_missing_file(self) -> None:
        result = runner.invoke(app, ["stack", "/nonexistent.schem", "2", "y"])
        assert result.exit_code == 1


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
