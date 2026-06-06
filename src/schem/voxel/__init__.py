"""3D mesh voxelization — convert OBJ/STL models into Minecraft schematics."""

from schem.voxel.voxelize import voxelize
from schem.voxel.mesh import Mesh, parse_obj, parse_stl

__all__ = ["voxelize", "Mesh", "parse_obj", "parse_stl"]
