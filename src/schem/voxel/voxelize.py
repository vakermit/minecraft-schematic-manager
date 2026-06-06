"""Core voxelization algorithm — convert triangle meshes to 3D voxel grids."""

from __future__ import annotations

import numpy as np

from schem.voxel.mesh import Mesh
from schem.voxel.palette import map_materials, nearest_block


def voxelize(
    mesh: Mesh,
    resolution: int,
    mode: str = "solid",
) -> tuple[np.ndarray, dict[int, str]]:
    """Voxelize a mesh into a 3D grid.

    Args:
        mesh: Input triangle mesh.
        resolution: Longest axis will be this many voxels.
        mode: "solid" (filled), "hollow" (shell), or "surface" (just mesh surface).

    Returns:
        (grid, palette) where grid is (height, length, width) uint8 ndarray
        of palette indices, and palette maps index -> block name.
        Index 0 is always air.
    """
    if mode not in ("solid", "hollow", "surface"):
        raise ValueError(f"Invalid mode '{mode}': must be 'solid', 'hollow', or 'surface'")

    if resolution < 1:
        raise ValueError(f"Resolution must be >= 1, got {resolution}")

    if len(mesh.faces) == 0 or len(mesh.vertices) == 0:
        # Empty mesh -> 1x1x1 air grid
        grid = np.zeros((1, 1, 1), dtype=np.uint8)
        return grid, {0: "minecraft:air"}

    # Step 1: Compute bounding box and scale
    bbox_min = mesh.vertices.min(axis=0)
    bbox_max = mesh.vertices.max(axis=0)
    bbox_extent = bbox_max - bbox_min

    # Avoid division by zero for flat meshes
    max_extent = bbox_extent.max()
    if max_extent < 1e-10:
        # Degenerate mesh (all vertices at same point)
        grid = np.zeros((1, 1, 1), dtype=np.uint8)
        grid[0, 0, 0] = 1
        return grid, {0: "minecraft:air", 1: "minecraft:stone"}

    scale = (resolution - 1) / max_extent if resolution > 1 else 1.0 / max_extent

    # Transform vertices to voxel space
    scaled_verts = (mesh.vertices - bbox_min) * scale

    # Determine grid dimensions
    grid_max = scaled_verts.max(axis=0)
    grid_width = max(1, int(np.ceil(grid_max[0])) + 1)
    grid_height = max(1, int(np.ceil(grid_max[1])) + 1)
    grid_length = max(1, int(np.ceil(grid_max[2])) + 1)

    # Clamp dimensions to resolution (safety)
    grid_width = min(grid_width, resolution)
    grid_height = min(grid_height, resolution)
    grid_length = min(grid_length, resolution)

    # Step 2: Build palette from materials
    # palette index 0 = air (always)
    palette: dict[int, str] = {0: "minecraft:air"}
    material_to_palette: dict[str, int] = {}

    # Map mesh materials to blocks
    block_mapping = map_materials(mesh.materials) if mesh.materials else {}

    # Default block for faces without material
    default_block = "minecraft:stone"
    default_palette_id = 1
    palette[default_palette_id] = default_block
    material_to_palette[""] = default_palette_id

    next_id = 2
    for mat_name, block_name in block_mapping.items():
        if block_name not in palette.values():
            palette[next_id] = block_name
            material_to_palette[mat_name] = next_id
            next_id += 1
        else:
            # Find existing palette id for this block
            for pid, bname in palette.items():
                if bname == block_name:
                    material_to_palette[mat_name] = pid
                    break

    # Grid: (height, length, width) = (Y, Z, X) to match Schematic YZX order
    grid = np.zeros((grid_height, grid_length, grid_width), dtype=np.uint8)

    # Step 3: Surface voxelization
    _surface_voxelize(grid, scaled_verts, mesh.faces, mesh.face_materials, material_to_palette)

    # Step 4: Fill based on mode
    if mode == "solid":
        _solid_fill(grid)
    elif mode == "hollow":
        _solid_fill(grid)
        _hollow_erode(grid)
    # mode == "surface" -> no additional processing

    return grid, palette


def _surface_voxelize(
    grid: np.ndarray,
    scaled_verts: np.ndarray,
    faces: np.ndarray,
    face_materials: list[str],
    material_to_palette: dict[str, int],
) -> None:
    """Rasterize triangle surfaces onto the voxel grid.

    For each triangle, compute its AABB in voxel space, then test each
    candidate voxel using the Separating Axis Theorem (SAT).
    """
    height, length, width = grid.shape
    box_half = np.array([0.5, 0.5, 0.5], dtype=np.float64)

    for fi in range(len(faces)):
        v0 = scaled_verts[faces[fi, 0]]
        v1 = scaled_verts[faces[fi, 1]]
        v2 = scaled_verts[faces[fi, 2]]

        # Get palette index for this face's material
        mat = face_materials[fi] if fi < len(face_materials) else ""
        pal_id = material_to_palette.get(mat, material_to_palette.get("", 1))

        # Compute triangle AABB in voxel coords
        tri_min = np.minimum(np.minimum(v0, v1), v2)
        tri_max = np.maximum(np.maximum(v0, v1), v2)

        # Voxel range to check (clamped to grid bounds)
        # X = axis 0, Y = axis 1, Z = axis 2 in scaled space
        # But grid is indexed as (Y, Z, X)
        x_min = max(0, int(np.floor(tri_min[0])))
        x_max = min(width - 1, int(np.floor(tri_max[0])))
        y_min = max(0, int(np.floor(tri_min[1])))
        y_max = min(height - 1, int(np.floor(tri_max[1])))
        z_min = max(0, int(np.floor(tri_min[2])))
        z_max = min(length - 1, int(np.floor(tri_max[2])))

        # Test each candidate voxel
        for y in range(y_min, y_max + 1):
            for z in range(z_min, z_max + 1):
                for x in range(x_min, x_max + 1):
                    # Voxel center
                    center = np.array([x + 0.5, y + 0.5, z + 0.5], dtype=np.float64)
                    if _triangle_intersects_aabb(v0, v1, v2, center, box_half):
                        grid[y, z, x] = pal_id


def _triangle_intersects_aabb(
    v0: np.ndarray,
    v1: np.ndarray,
    v2: np.ndarray,
    box_center: np.ndarray,
    box_half: np.ndarray,
) -> bool:
    """Test if triangle (v0, v1, v2) intersects an axis-aligned bounding box.

    Uses the Separating Axis Theorem with 13 axes:
    - 3 AABB face normals (coordinate axes)
    - 1 triangle normal
    - 9 edge cross-product axes (3 triangle edges x 3 coordinate axes)
    """
    # Translate so box center is at origin
    t0 = v0 - box_center
    t1 = v1 - box_center
    t2 = v2 - box_center

    # Triangle edges
    e0 = t1 - t0
    e1 = t2 - t1
    e2 = t0 - t2

    # Test 3 AABB face normals (X, Y, Z axes)
    for i in range(3):
        coords = (t0[i], t1[i], t2[i])
        if min(coords) > box_half[i] or max(coords) < -box_half[i]:
            return False

    # Test triangle normal
    normal = np.cross(e0, e1)
    norm_len = np.linalg.norm(normal)
    if norm_len > 1e-10:
        d = np.dot(normal, t0)
        r = (
            box_half[0] * abs(normal[0])
            + box_half[1] * abs(normal[1])
            + box_half[2] * abs(normal[2])
        )
        if abs(d) > r:
            return False

    # Test 9 edge cross-product axes
    axes_unit = [
        np.array([1.0, 0.0, 0.0]),
        np.array([0.0, 1.0, 0.0]),
        np.array([0.0, 0.0, 1.0]),
    ]
    edges = [e0, e1, e2]

    for edge in edges:
        for axis in axes_unit:
            a = np.cross(edge, axis)
            a_len = np.linalg.norm(a)
            if a_len < 1e-10:
                continue
            # Project triangle vertices onto this axis
            p0 = np.dot(a, t0)
            p1 = np.dot(a, t1)
            p2 = np.dot(a, t2)
            # Project box onto this axis
            r = (
                box_half[0] * abs(a[0])
                + box_half[1] * abs(a[1])
                + box_half[2] * abs(a[2])
            )
            if min(p0, p1, p2) > r or max(p0, p1, p2) < -r:
                return False

    return True


def _solid_fill(grid: np.ndarray) -> None:
    """Fill interior of a surface-voxelized grid using Y-axis ray parity.

    For each (x, z) column, scan along Y. Track parity — when we cross a
    surface voxel, toggle inside/outside. Fill inside voxels with the
    material of the surface they entered through.
    """
    height, length, width = grid.shape

    for x in range(width):
        for z in range(length):
            inside = False
            fill_id: int = 1  # default fill material

            for y in range(height):
                val = grid[y, z, x]
                if val != 0:
                    # Surface voxel — toggle parity and remember material
                    inside = not inside
                    fill_id = val
                elif inside:
                    # Interior voxel — fill
                    grid[y, z, x] = fill_id


def _hollow_erode(grid: np.ndarray) -> None:
    """Erode interior voxels — keep only the shell.

    A voxel is interior (and thus removed) if all 6-connected neighbors
    are also non-air. This preserves the outer surface.
    """
    height, length, width = grid.shape

    # Build a mask of voxels to clear
    to_clear = np.zeros_like(grid, dtype=np.bool_)

    for y in range(height):
        for z in range(length):
            for x in range(width):
                if grid[y, z, x] == 0:
                    continue
                # Check all 6 neighbors
                if (
                    y > 0
                    and y < height - 1
                    and z > 0
                    and z < length - 1
                    and x > 0
                    and x < width - 1
                    and grid[y - 1, z, x] != 0
                    and grid[y + 1, z, x] != 0
                    and grid[y, z - 1, x] != 0
                    and grid[y, z + 1, x] != 0
                    and grid[y, z, x - 1] != 0
                    and grid[y, z, x + 1] != 0
                ):
                    to_clear[y, z, x] = True

    grid[to_clear] = 0
