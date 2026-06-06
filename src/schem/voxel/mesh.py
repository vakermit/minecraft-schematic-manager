"""Mesh data structure and OBJ/STL parsers."""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np


@dataclass
class Mesh:
    """Indexed triangle mesh with optional per-face materials."""

    vertices: np.ndarray  # (N, 3) float64
    faces: np.ndarray  # (M, 3) int indices into vertices
    face_materials: list[str]  # per-face material name (len M), "" if none
    materials: dict[str, tuple[float, float, float]] = field(
        default_factory=dict
    )  # material_name -> RGB (0-1)


def parse_mtl(path: Path) -> dict[str, tuple[float, float, float]]:
    """Parse a Wavefront .mtl file for diffuse colors.

    Returns a dict mapping material name to (r, g, b) floats in [0, 1].
    """
    materials: dict[str, tuple[float, float, float]] = {}
    current_name: str | None = None

    if not path.exists():
        return materials

    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        parts = stripped.split()
        keyword = parts[0]

        if keyword == "newmtl" and len(parts) >= 2:
            current_name = parts[1]
        elif keyword == "Kd" and len(parts) >= 4 and current_name is not None:
            r = float(parts[1])
            g = float(parts[2])
            b = float(parts[3])
            materials[current_name] = (
                max(0.0, min(1.0, r)),
                max(0.0, min(1.0, g)),
                max(0.0, min(1.0, b)),
            )

    return materials


def parse_obj(path: Path) -> Mesh:
    """Parse a Wavefront OBJ file into an indexed triangle mesh.

    Handles:
    - v x y z (vertex positions)
    - f v1 v2 v3 [v4] (faces, with optional vt/vn components)
    - Negative face indices (relative to end of vertex list)
    - Quad triangulation (split into 2 triangles)
    - usemtl (per-face material tracking)
    - mtllib (load associated .mtl file for colors)
    """
    vertices: list[list[float]] = []
    faces: list[list[int]] = []
    face_materials: list[str] = []
    materials: dict[str, tuple[float, float, float]] = {}
    current_material: str = ""

    text = path.read_text(encoding="utf-8", errors="replace")

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        parts = stripped.split()
        keyword = parts[0]

        if keyword == "v" and len(parts) >= 4:
            vertices.append([float(parts[1]), float(parts[2]), float(parts[3])])

        elif keyword == "f" and len(parts) >= 4:
            # Parse face vertex indices (handle v, v/vt, v/vt/vn, v//vn)
            indices: list[int] = []
            for token in parts[1:]:
                vi_str = token.split("/")[0]
                vi = int(vi_str)
                # Handle negative indices (relative to end)
                if vi < 0:
                    vi = len(vertices) + vi
                else:
                    vi = vi - 1  # OBJ is 1-indexed
                indices.append(vi)

            # Triangulate: fan from first vertex
            for i in range(1, len(indices) - 1):
                faces.append([indices[0], indices[i], indices[i + 1]])
                face_materials.append(current_material)

        elif keyword == "usemtl" and len(parts) >= 2:
            current_material = parts[1]

        elif keyword == "mtllib" and len(parts) >= 2:
            mtl_path = path.parent / parts[1]
            materials.update(parse_mtl(mtl_path))

    if not vertices:
        return Mesh(
            vertices=np.zeros((0, 3), dtype=np.float64),
            faces=np.zeros((0, 3), dtype=np.intp),
            face_materials=[],
            materials=materials,
        )

    return Mesh(
        vertices=np.array(vertices, dtype=np.float64),
        faces=np.array(faces, dtype=np.intp) if faces else np.zeros((0, 3), dtype=np.intp),
        face_materials=face_materials,
        materials=materials,
    )


def parse_stl(path: Path) -> Mesh:
    """Parse an STL file (binary or ASCII) into an indexed triangle mesh.

    Deduplicates vertices by proximity (tolerance 1e-7) to build indexed faces.
    STL has no material information so all face_materials are empty strings.
    """
    data = path.read_bytes()

    # Detect ASCII vs binary: ASCII starts with "solid" and contains "facet"
    is_ascii = False
    if data[:5] == b"solid":
        # Check for "facet" in first 1000 bytes to confirm ASCII
        # (binary files can also start with "solid" in the header)
        header_sample = data[:1000]
        if b"facet" in header_sample:
            is_ascii = True

    if is_ascii:
        return _parse_stl_ascii(data.decode("utf-8", errors="replace"))
    else:
        return _parse_stl_binary(data)


def _parse_stl_ascii(text: str) -> Mesh:
    """Parse ASCII STL format."""
    raw_vertices: list[list[float]] = []

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("vertex"):
            parts = stripped.split()
            if len(parts) >= 4:
                raw_vertices.append([float(parts[1]), float(parts[2]), float(parts[3])])

    if not raw_vertices:
        return Mesh(
            vertices=np.zeros((0, 3), dtype=np.float64),
            faces=np.zeros((0, 3), dtype=np.intp),
            face_materials=[],
            materials={},
        )

    all_verts = np.array(raw_vertices, dtype=np.float64)
    return _deduplicate_and_index(all_verts)


def _parse_stl_binary(data: bytes) -> Mesh:
    """Parse binary STL format."""
    if len(data) < 84:
        return Mesh(
            vertices=np.zeros((0, 3), dtype=np.float64),
            faces=np.zeros((0, 3), dtype=np.intp),
            face_materials=[],
            materials={},
        )

    # Skip 80-byte header, read triangle count
    num_triangles = struct.unpack_from("<I", data, 80)[0]

    if num_triangles == 0:
        return Mesh(
            vertices=np.zeros((0, 3), dtype=np.float64),
            faces=np.zeros((0, 3), dtype=np.intp),
            face_materials=[],
            materials={},
        )

    # Each triangle: 12 floats (normal + 3 verts) + 2 bytes attribute = 50 bytes
    expected_size = 84 + num_triangles * 50
    if len(data) < expected_size:
        raise ValueError(
            f"Binary STL file too short: expected {expected_size} bytes, got {len(data)}"
        )

    raw_vertices = np.zeros((num_triangles * 3, 3), dtype=np.float64)
    offset = 84

    for i in range(num_triangles):
        # Skip normal (3 floats = 12 bytes)
        offset += 12
        # Read 3 vertices (9 floats = 36 bytes)
        for j in range(3):
            x, y, z = struct.unpack_from("<fff", data, offset)
            raw_vertices[i * 3 + j] = [x, y, z]
            offset += 12
        # Skip 2-byte attribute
        offset += 2

    return _deduplicate_and_index(raw_vertices)


def _deduplicate_and_index(raw_vertices: np.ndarray) -> Mesh:
    """Deduplicate vertices by proximity and build indexed face array.

    raw_vertices is (N*3, 3) where every 3 consecutive rows form a triangle.
    """
    num_raw = len(raw_vertices)
    num_triangles = num_raw // 3

    if num_triangles == 0:
        return Mesh(
            vertices=np.zeros((0, 3), dtype=np.float64),
            faces=np.zeros((0, 3), dtype=np.intp),
            face_materials=[],
            materials={},
        )

    # Round to tolerance for deduplication
    tolerance = 1e-7
    rounded = np.round(raw_vertices / tolerance) * tolerance

    # Use a dict for deduplication (hashable tuple keys)
    unique_verts: list[np.ndarray] = []
    vert_map: dict[tuple[float, float, float], int] = {}
    indices = np.zeros(num_raw, dtype=np.intp)

    for i in range(num_raw):
        key = (rounded[i, 0], rounded[i, 1], rounded[i, 2])
        if key in vert_map:
            indices[i] = vert_map[key]
        else:
            idx = len(unique_verts)
            vert_map[key] = idx
            unique_verts.append(raw_vertices[i])
            indices[i] = idx

    vertices = np.array(unique_verts, dtype=np.float64)
    faces = indices.reshape(num_triangles, 3)
    face_materials = [""] * num_triangles

    return Mesh(
        vertices=vertices,
        faces=faces,
        face_materials=face_materials,
        materials={},
    )
