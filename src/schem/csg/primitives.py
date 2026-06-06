"""Shape generators for the CSG DSL.

Each primitive function returns a set of (x, y, z) tuples representing
filled positions in 3D space.
"""

from __future__ import annotations

import math


def cube(args: list[int]) -> set[tuple[int, int, int]]:
    """Generate a filled rectangular prism.

    Args: x1 y1 z1 x2 y2 z2 — two opposing corners.
    If 3 args: treat as width height length starting at origin.
    If 6 args: explicit corners (min to max).
    """
    if len(args) == 3:
        w, h, l = args
        x1, y1, z1 = 0, 0, 0
        x2, y2, z2 = w - 1, h - 1, l - 1
    elif len(args) == 6:
        x1, y1, z1, x2, y2, z2 = args
    else:
        raise ValueError(f"cube expects 3 or 6 arguments, got {len(args)}")

    # Normalize corners
    x1, x2 = min(x1, x2), max(x1, x2)
    y1, y2 = min(y1, y2), max(y1, y2)
    z1, z2 = min(z1, z2), max(z1, z2)

    positions: set[tuple[int, int, int]] = set()
    for x in range(x1, x2 + 1):
        for y in range(y1, y2 + 1):
            for z in range(z1, z2 + 1):
                positions.add((x, y, z))
    return positions


def sphere(args: list[int]) -> set[tuple[int, int, int]]:
    """Generate a filled sphere.

    Args: rx ry rz — radii in each axis (ellipsoid).
    If 1 arg: uniform sphere with that radius.
    If 3 args: ellipsoid with separate radii.
    """
    if len(args) == 1:
        rx = ry = rz = args[0]
    elif len(args) == 3:
        rx, ry, rz = args
    else:
        raise ValueError(f"sphere expects 1 or 3 arguments, got {len(args)}")

    positions: set[tuple[int, int, int]] = set()
    for x in range(-rx, rx + 1):
        for y in range(-ry, ry + 1):
            for z in range(-rz, rz + 1):
                # Ellipsoid equation: (x/rx)^2 + (y/ry)^2 + (z/rz)^2 <= 1
                dx = x / rx if rx > 0 else 0
                dy = y / ry if ry > 0 else 0
                dz = z / rz if rz > 0 else 0
                if dx * dx + dy * dy + dz * dz <= 1.0:
                    positions.add((x, y, z))
    return positions


def cylinder(args: list[int]) -> set[tuple[int, int, int]]:
    """Generate a filled cylinder along the Y axis.

    Args: radius height
    If 3 args: rx rz height (elliptical cross-section)
    """
    if len(args) == 2:
        radius, height = args
        rx = rz = radius
    elif len(args) == 3:
        rx, rz, height = args
    else:
        raise ValueError(f"cylinder expects 2 or 3 arguments, got {len(args)}")

    positions: set[tuple[int, int, int]] = set()
    for y in range(height):
        for x in range(-rx, rx + 1):
            for z in range(-rz, rz + 1):
                dx = x / rx if rx > 0 else 0
                dz = z / rz if rz > 0 else 0
                if dx * dx + dz * dz <= 1.0:
                    positions.add((x, y, z))
    return positions


def pyramid(args: list[int]) -> set[tuple[int, int, int]]:
    """Generate a filled pyramid.

    Args: base_size height
    Pyramid with square base centered at origin, pointing up.
    """
    if len(args) == 2:
        base_size, height = args
    else:
        raise ValueError(f"pyramid expects 2 arguments, got {len(args)}")

    positions: set[tuple[int, int, int]] = set()
    half_base = base_size // 2

    for y in range(height):
        # Linear interpolation of radius from base to tip
        progress = y / max(height - 1, 1)
        current_half = int(half_base * (1.0 - progress))
        for x in range(-current_half, current_half + 1):
            for z in range(-current_half, current_half + 1):
                positions.add((x, y, z))
    return positions


def dome(args: list[int]) -> set[tuple[int, int, int]]:
    """Generate a filled dome (upper hemisphere).

    Args: radius
    If 3 args: rx ry rz (ellipsoidal dome)
    """
    if len(args) == 1:
        rx = rz = args[0]
        ry = args[0]
    elif len(args) == 3:
        rx, ry, rz = args
    else:
        raise ValueError(f"dome expects 1 or 3 arguments, got {len(args)}")

    positions: set[tuple[int, int, int]] = set()
    for x in range(-rx, rx + 1):
        for y in range(0, ry + 1):  # Only upper half
            for z in range(-rz, rz + 1):
                dx = x / rx if rx > 0 else 0
                dy = y / ry if ry > 0 else 0
                dz = z / rz if rz > 0 else 0
                if dx * dx + dy * dy + dz * dz <= 1.0:
                    positions.add((x, y, z))
    return positions


def wall(args: list[int]) -> set[tuple[int, int, int]]:
    """Generate a flat wall (1-block thick plane).

    Args: width height — wall in XY plane at z=0.
    """
    if len(args) == 2:
        width, height = args
    else:
        raise ValueError(f"wall expects 2 arguments, got {len(args)}")

    positions: set[tuple[int, int, int]] = set()
    for x in range(width):
        for y in range(height):
            positions.add((x, y, 0))
    return positions


def floor(args: list[int]) -> set[tuple[int, int, int]]:
    """Generate a flat floor (1-block thick plane).

    Args: width length — floor in XZ plane at y=0.
    """
    if len(args) == 2:
        width, length = args
    else:
        raise ValueError(f"floor expects 2 arguments, got {len(args)}")

    positions: set[tuple[int, int, int]] = set()
    for x in range(width):
        for z in range(length):
            positions.add((x, 0, z))
    return positions


# Registry of primitive generators
PRIMITIVES: dict[str, type[object]] = {}  # Not used; direct dispatch below

def generate_primitive(shape: str, args: list[int]) -> set[tuple[int, int, int]]:
    """Dispatch to the appropriate shape generator."""
    generators = {
        "cube": cube,
        "sphere": sphere,
        "cylinder": cylinder,
        "pyramid": pyramid,
        "dome": dome,
        "wall": wall,
        "floor": floor,
    }
    if shape not in generators:
        raise ValueError(f"Unknown primitive shape: '{shape}'")
    return generators[shape](args)
