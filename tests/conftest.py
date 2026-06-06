"""Shared test fixtures for schem tests."""

from __future__ import annotations

import pytest

from schem.core.schematic import Schematic


@pytest.fixture
def simple_schematic() -> Schematic:
    """A 3x3x3 schematic with stone and air."""
    palette = {0: "minecraft:air", 1: "minecraft:stone"}
    blocks = bytearray(27)
    # Fill bottom layer with stone
    for z in range(3):
        for x in range(3):
            idx = 0 * 3 * 3 + z * 3 + x  # y=0
            blocks[idx] = 1
    return Schematic(width=3, height=3, length=3, palette=palette, blocks=blocks)


@pytest.fixture
def empty_schematic() -> Schematic:
    """A 1x1x1 schematic with just air."""
    return Schematic(
        width=1,
        height=1,
        length=1,
        palette={0: "minecraft:air"},
    )
