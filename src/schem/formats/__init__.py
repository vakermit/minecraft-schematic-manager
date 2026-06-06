"""Format plugin architecture for schematic file formats."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from schem.core.schematic import Schematic


@runtime_checkable
class FormatPlugin(Protocol):
    """Protocol for schematic format readers/writers."""

    name: str
    extensions: list[str]

    def read(self, path: Path) -> Schematic: ...
    def write(self, schematic: Schematic, path: Path) -> None: ...
    def detect(self, path: Path) -> bool: ...


class FormatRegistry:
    """Registry mapping extensions and names to format plugins."""

    def __init__(self) -> None:
        self._by_name: dict[str, FormatPlugin] = {}
        self._by_extension: dict[str, FormatPlugin] = {}

    def register(self, plugin: FormatPlugin) -> None:
        """Register a format plugin."""
        self._by_name[plugin.name] = plugin
        for ext in plugin.extensions:
            normalized = ext.lower().lstrip(".")
            self._by_extension[normalized] = plugin

    def get_by_name(self, name: str) -> FormatPlugin | None:
        """Look up a plugin by format name."""
        return self._by_name.get(name)

    def get_by_extension(self, ext: str) -> FormatPlugin | None:
        """Look up a plugin by file extension."""
        normalized = ext.lower().lstrip(".")
        return self._by_extension.get(normalized)

    def detect(self, path: Path) -> FormatPlugin | None:
        """Try to detect the format of a file by probing each plugin."""
        for plugin in self._by_name.values():
            try:
                if plugin.detect(path):
                    return plugin
            except Exception:
                continue
        return None

    def get_for_path(self, path: Path) -> FormatPlugin | None:
        """Get the appropriate plugin for a file path (by extension, then detection)."""
        ext = path.suffix.lstrip(".")
        plugin = self.get_by_extension(ext)
        if plugin is not None:
            return plugin
        return self.detect(path)

    @property
    def available_formats(self) -> list[str]:
        """List all registered format names."""
        return list(self._by_name.keys())


# Global registry instance
registry = FormatRegistry()


def register_all() -> None:
    """Register all built-in format plugins."""
    from schem.formats.vanilla import VanillaFormat
    from schem.formats.sponge import SpongeFormat
    from schem.formats.legacy import LegacyFormat
    from schem.formats.create import CreateFormat
    from schem.formats.buildgadget import BuildGadgetFormat, BuildGadgetCopyPasteFormat

    registry.register(VanillaFormat())
    registry.register(SpongeFormat())
    registry.register(LegacyFormat())
    registry.register(CreateFormat())
    registry.register(BuildGadgetFormat())
    registry.register(BuildGadgetCopyPasteFormat())


register_all()
