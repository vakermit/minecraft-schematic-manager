"""Boolean set operations for CSG."""

from __future__ import annotations


def union(
    *shapes: set[tuple[int, int, int]],
) -> set[tuple[int, int, int]]:
    """Combine all shapes (logical OR)."""
    result: set[tuple[int, int, int]] = set()
    for shape in shapes:
        result |= shape
    return result


def difference(
    base: set[tuple[int, int, int]],
    *subtracted: set[tuple[int, int, int]],
) -> set[tuple[int, int, int]]:
    """First shape minus all subsequent shapes."""
    result = set(base)
    for shape in subtracted:
        result -= shape
    return result


def intersection(
    *shapes: set[tuple[int, int, int]],
) -> set[tuple[int, int, int]]:
    """Keep only positions present in ALL shapes."""
    if not shapes:
        return set()
    result = set(shapes[0])
    for shape in shapes[1:]:
        result &= shape
    return result
