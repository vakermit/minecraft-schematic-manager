"""Tests for format plugins and registry."""

from __future__ import annotations

import pytest

from schem.core.schematic import Schematic
from schem.formats import FormatPlugin, FormatRegistry, registry
from schem.formats.create import CreateFormat
from schem.formats.buildgadget import BuildGadgetFormat, BuildGadgetCopyPasteFormat


class TestFormatRegistry:
    def test_registry_has_all_formats(self) -> None:
        names = registry.available_formats
        assert "vanilla" in names
        assert "sponge" in names
        assert "legacy" in names
        assert "create" in names
        assert "buildgadget" in names

    def test_get_by_extension(self) -> None:
        plugin = registry.get_by_extension("schem")
        assert plugin is not None
        assert plugin.name == "sponge"

    def test_get_by_extension_with_dot(self) -> None:
        plugin = registry.get_by_extension(".schem")
        assert plugin is not None
        assert plugin.name == "sponge"

    def test_get_by_name(self) -> None:
        plugin = registry.get_by_name("legacy")
        assert plugin is not None
        assert plugin.name == "legacy"

    def test_unknown_extension_returns_none(self) -> None:
        assert registry.get_by_extension("xyz") is None

    def test_unknown_name_returns_none(self) -> None:
        assert registry.get_by_name("nonexistent") is None


class TestCreateFormat:
    def test_write_and_read_roundtrip(self, tmp_path) -> None:
        fmt = CreateFormat()
        s = Schematic(width=3, height=3, length=3, palette={0: "minecraft:air"})
        s.set_block(1, 1, 1, "minecraft:stone")
        s.set_block(0, 0, 0, "minecraft:structure_void")

        out = tmp_path / "test.nbt"
        fmt.write(s, out)

        loaded = fmt.read(out)
        # Structure void should be converted to air on write
        assert loaded.get_block(0, 0, 0) == "minecraft:air"
        assert loaded.get_block(1, 1, 1) == "minecraft:stone"

    def test_structure_void_filtered(self, tmp_path) -> None:
        fmt = CreateFormat()
        s = Schematic(width=2, height=1, length=1, palette={0: "minecraft:air"})
        s.set_block(0, 0, 0, "minecraft:structure_void")
        s.set_block(1, 0, 0, "minecraft:oak_planks")

        out = tmp_path / "create_test.nbt"
        fmt.write(s, out)

        loaded = fmt.read(out)
        assert loaded.get_block(0, 0, 0) == "minecraft:air"
        assert loaded.get_block(1, 0, 0) == "minecraft:oak_planks"

    def test_detect_nonexistent_returns_false(self, tmp_path) -> None:
        fmt = CreateFormat()
        assert fmt.detect(tmp_path / "nonexistent.nbt") is False


class TestBuildGadgetFormat:
    def test_write_and_read_roundtrip(self, tmp_path) -> None:
        fmt = BuildGadgetFormat()
        s = Schematic(width=3, height=3, length=3, palette={0: "minecraft:air"})
        s.set_block(0, 0, 0, "minecraft:stone")
        s.set_block(2, 2, 2, "minecraft:granite")

        out = tmp_path / "test.bg"
        fmt.write(s, out)

        loaded = fmt.read(out)
        assert loaded.width == 3
        assert loaded.height == 3
        assert loaded.length == 3
        # Non-air blocks should survive roundtrip
        non_air = {
            name: count
            for name, count in loaded.block_count().items()
            if name != "minecraft:air"
        }
        assert "minecraft:stone" in non_air
        assert "minecraft:granite" in non_air

    def test_detect_nonexistent_returns_false(self, tmp_path) -> None:
        fmt = BuildGadgetFormat()
        assert fmt.detect(tmp_path / "nonexistent.bg") is False

    def test_detect_valid_file(self, tmp_path) -> None:
        fmt = BuildGadgetFormat()
        s = Schematic(width=2, height=1, length=1, palette={0: "minecraft:air"})
        s.set_block(0, 0, 0, "minecraft:cobblestone")
        out = tmp_path / "detect_test.bg"
        fmt.write(s, out)
        assert fmt.detect(out) is True


class TestBuildGadgetCopyPasteFormat:
    def test_write_and_read_roundtrip(self, tmp_path) -> None:
        fmt = BuildGadgetCopyPasteFormat()
        s = Schematic(width=4, height=3, length=4, palette={0: "minecraft:air"})
        s.set_block(0, 0, 0, "minecraft:stone")
        s.set_block(1, 1, 1, "minecraft:oak_planks")
        s.set_block(3, 2, 3, "minecraft:granite")

        out = tmp_path / "test.bgcp"
        fmt.write(s, out)

        loaded = fmt.read(out)
        assert loaded.width == 4
        assert loaded.height == 3
        assert loaded.length == 4
        non_air = {
            name: count
            for name, count in loaded.block_count().items()
            if name != "minecraft:air"
        }
        assert "minecraft:stone" in non_air
        assert "minecraft:oak_planks" in non_air
        assert "minecraft:granite" in non_air

    def test_registry_has_copypaste(self) -> None:
        assert "bg-copypaste" in registry.available_formats
        plugin = registry.get_by_extension("bgcp")
        assert plugin is not None
        assert plugin.name == "bg-copypaste"

    def test_detect_valid_file(self, tmp_path) -> None:
        fmt = BuildGadgetCopyPasteFormat()
        s = Schematic(width=2, height=2, length=2, palette={0: "minecraft:air"})
        s.set_block(0, 0, 0, "minecraft:cobblestone")
        out = tmp_path / "detect_test.bgcp"
        fmt.write(s, out)
        assert fmt.detect(out) is True

    def test_detect_nonexistent_returns_false(self, tmp_path) -> None:
        fmt = BuildGadgetCopyPasteFormat()
        assert fmt.detect(tmp_path / "nonexistent.bgcp") is False

    def test_is_format_plugin(self) -> None:
        assert isinstance(BuildGadgetCopyPasteFormat(), FormatPlugin)


class TestFormatPluginProtocol:
    def test_sponge_is_format_plugin(self) -> None:
        from schem.formats.sponge import SpongeFormat
        assert isinstance(SpongeFormat(), FormatPlugin)

    def test_vanilla_is_format_plugin(self) -> None:
        from schem.formats.vanilla import VanillaFormat
        assert isinstance(VanillaFormat(), FormatPlugin)

    def test_legacy_is_format_plugin(self) -> None:
        from schem.formats.legacy import LegacyFormat
        assert isinstance(LegacyFormat(), FormatPlugin)

    def test_create_is_format_plugin(self) -> None:
        assert isinstance(CreateFormat(), FormatPlugin)

    def test_buildgadget_is_format_plugin(self) -> None:
        assert isinstance(BuildGadgetFormat(), FormatPlugin)
