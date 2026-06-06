"""Type definitions for Minecraft block data."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class BlockState:
    """A Minecraft block state: namespace:name[property=value,...]."""

    name: str  # e.g. "minecraft:stone_bricks"
    properties: dict[str, str] = field(default_factory=dict)

    def to_string(self) -> str:
        """Serialize to the standard block state string format."""
        if not self.properties:
            return self.name
        props = ",".join(f"{k}={v}" for k, v in sorted(self.properties.items()))
        return f"{self.name}[{props}]"

    @classmethod
    def from_string(cls, s: str) -> BlockState:
        """Parse a block state string like 'minecraft:stone[facing=north]'."""
        if "[" not in s:
            return cls(name=s)
        name, rest = s.split("[", 1)
        rest = rest.rstrip("]")
        properties: dict[str, str] = {}
        if rest:
            for pair in rest.split(","):
                key, value = pair.split("=", 1)
                properties[key.strip()] = value.strip()
        return cls(name=name, properties=properties)

    def __str__(self) -> str:
        return self.to_string()


@dataclass
class BlockEntity:
    """A block entity (tile entity) at a specific position."""

    x: int
    y: int
    z: int
    id: str  # e.g. "minecraft:chest"
    data: dict[str, Any] = field(default_factory=dict)

    @property
    def pos(self) -> tuple[int, int, int]:
        return (self.x, self.y, self.z)
