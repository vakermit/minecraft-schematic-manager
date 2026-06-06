"""Material-to-Minecraft-block color mapping."""

from __future__ import annotations


# Default color -> block mapping (approximate RGB for common MC blocks)
BLOCK_COLORS: dict[str, tuple[float, float, float]] = {
    # Wool variants
    "minecraft:white_wool": (1.0, 1.0, 1.0),
    "minecraft:orange_wool": (0.85, 0.46, 0.13),
    "minecraft:magenta_wool": (0.70, 0.24, 0.67),
    "minecraft:light_blue_wool": (0.40, 0.56, 0.85),
    "minecraft:yellow_wool": (0.96, 0.80, 0.19),
    "minecraft:lime_wool": (0.44, 0.75, 0.15),
    "minecraft:pink_wool": (0.90, 0.55, 0.62),
    "minecraft:gray_wool": (0.25, 0.25, 0.25),
    "minecraft:light_gray_wool": (0.60, 0.60, 0.55),
    "minecraft:cyan_wool": (0.09, 0.47, 0.53),
    "minecraft:purple_wool": (0.44, 0.19, 0.62),
    "minecraft:blue_wool": (0.18, 0.18, 0.65),
    "minecraft:brown_wool": (0.40, 0.26, 0.15),
    "minecraft:green_wool": (0.33, 0.42, 0.18),
    "minecraft:red_wool": (0.64, 0.17, 0.17),
    "minecraft:black_wool": (0.08, 0.08, 0.08),
    # Concrete variants
    "minecraft:white_concrete": (0.81, 0.83, 0.85),
    "minecraft:orange_concrete": (0.88, 0.48, 0.05),
    "minecraft:magenta_concrete": (0.65, 0.20, 0.60),
    "minecraft:light_blue_concrete": (0.22, 0.48, 0.72),
    "minecraft:yellow_concrete": (0.94, 0.72, 0.11),
    "minecraft:lime_concrete": (0.49, 0.73, 0.09),
    "minecraft:pink_concrete": (0.84, 0.42, 0.50),
    "minecraft:gray_concrete": (0.21, 0.24, 0.28),
    "minecraft:light_gray_concrete": (0.49, 0.49, 0.45),
    "minecraft:cyan_concrete": (0.09, 0.43, 0.49),
    "minecraft:purple_concrete": (0.39, 0.14, 0.55),
    "minecraft:blue_concrete": (0.17, 0.19, 0.61),
    "minecraft:brown_concrete": (0.38, 0.23, 0.12),
    "minecraft:green_concrete": (0.28, 0.35, 0.14),
    "minecraft:red_concrete": (0.56, 0.15, 0.15),
    "minecraft:black_concrete": (0.05, 0.05, 0.07),
    # Stone variants
    "minecraft:stone": (0.50, 0.50, 0.50),
    "minecraft:granite": (0.60, 0.40, 0.30),
    "minecraft:diorite": (0.75, 0.75, 0.75),
    "minecraft:andesite": (0.53, 0.53, 0.53),
    # Wood
    "minecraft:oak_planks": (0.65, 0.50, 0.30),
    "minecraft:spruce_planks": (0.40, 0.28, 0.15),
    "minecraft:dark_oak_planks": (0.25, 0.15, 0.08),
    "minecraft:birch_planks": (0.80, 0.72, 0.50),
    # Natural
    "minecraft:sand": (0.87, 0.82, 0.62),
    "minecraft:red_sandstone": (0.72, 0.40, 0.15),
    "minecraft:terracotta": (0.60, 0.38, 0.28),
    # Mineral blocks
    "minecraft:iron_block": (0.77, 0.77, 0.77),
    "minecraft:gold_block": (0.98, 0.82, 0.15),
    "minecraft:diamond_block": (0.38, 0.85, 0.82),
    "minecraft:emerald_block": (0.25, 0.78, 0.35),
    "minecraft:lapis_block": (0.12, 0.22, 0.60),
    # Nether
    "minecraft:netherrack": (0.44, 0.15, 0.15),
    # Light
    "minecraft:glowstone": (0.95, 0.80, 0.45),
    # Ocean
    "minecraft:prismarine": (0.35, 0.60, 0.55),
    # Quartz
    "minecraft:quartz_block": (0.92, 0.90, 0.87),
}

# Palette subsets for the --palette CLI option
PALETTE_CONCRETE: set[str] = {k for k in BLOCK_COLORS if "concrete" in k}
PALETTE_WOOL: set[str] = {k for k in BLOCK_COLORS if "wool" in k}
PALETTE_STONE: set[str] = {
    k
    for k in BLOCK_COLORS
    if any(
        s in k
        for s in (
            "stone",
            "granite",
            "diorite",
            "andesite",
            "quartz",
            "terracotta",
            "iron_block",
        )
    )
}


def nearest_block(
    r: float,
    g: float,
    b: float,
    allowed: set[str] | None = None,
) -> str:
    """Find the nearest Minecraft block to an RGB color using Euclidean distance.

    Args:
        r, g, b: Target color in [0, 1].
        allowed: If provided, only consider blocks in this set.

    Returns:
        The block name with minimum color distance.
    """
    best_block = "minecraft:stone"
    best_dist = float("inf")

    for block, (br, bg, bb) in BLOCK_COLORS.items():
        if allowed is not None and block not in allowed:
            continue
        dist = (r - br) ** 2 + (g - bg) ** 2 + (b - bb) ** 2
        if dist < best_dist:
            best_dist = dist
            best_block = block

    return best_block


def map_materials(
    materials: dict[str, tuple[float, float, float]],
    palette_type: str = "concrete",
) -> dict[str, str]:
    """Map material names to Minecraft block names based on their diffuse color.

    Args:
        materials: Dict of material_name -> (r, g, b).
        palette_type: One of "concrete", "wool", "stone", or "all".

    Returns:
        Dict of material_name -> minecraft block name.
    """
    if palette_type == "concrete":
        allowed = PALETTE_CONCRETE
    elif palette_type == "wool":
        allowed = PALETTE_WOOL
    elif palette_type == "stone":
        allowed = PALETTE_STONE
    else:
        allowed = None  # Use all blocks

    return {name: nearest_block(*rgb, allowed=allowed) for name, rgb in materials.items()}
