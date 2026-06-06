"""CLI interface for schem — the ImageMagick of Minecraft schematics."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import typer

from schem.core.schematic import Schematic
from schem.core import operations as ops
from schem.formats import registry

app = typer.Typer(
    help="schem -- the ImageMagick of Minecraft schematics",
    no_args_is_help=True,
)


def _error(message: str, exit_code: int = 1) -> None:
    """Print an error message and exit."""
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(code=exit_code)


@app.command()
def convert(
    input_file: Path = typer.Argument(..., help="Input schematic file"),
    output_file: Path = typer.Argument(..., help="Output schematic file"),
    format: str | None = typer.Option(
        None, "--format", "-f", help="Output format (auto-detected from extension if not specified)"
    ),
) -> None:
    """Convert between schematic formats."""
    if not input_file.exists():
        _error(f"Input file not found: {input_file}")

    # Detect input format
    input_plugin = registry.get_for_path(input_file)
    if input_plugin is None:
        _error(f"Cannot detect format for input file: {input_file}")
        return  # unreachable but satisfies type checker

    # Determine output format
    if format is not None:
        output_plugin = registry.get_by_name(format)
        if output_plugin is None:
            available = ", ".join(registry.available_formats)
            _error(f"Unknown output format: '{format}'. Available: {available}")
            return
    else:
        output_plugin = registry.get_for_path(output_file)
        if output_plugin is None:
            _error(
                f"Cannot determine output format from extension: {output_file.suffix}. "
                f"Use --format to specify."
            )
            return

    try:
        schematic = input_plugin.read(input_file)
    except NotImplementedError as e:
        _error(str(e))
        return
    except Exception as e:
        _error(f"Failed to read input file: {e}", exit_code=2)
        return

    try:
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_plugin.write(schematic, output_file)
    except NotImplementedError as e:
        _error(str(e))
        return
    except Exception as e:
        _error(f"Failed to write output file: {e}", exit_code=2)
        return

    typer.echo(
        f"Converted {input_file.name} ({input_plugin.name}) -> "
        f"{output_file.name} ({output_plugin.name})"
    )


@app.command()
def compile(
    input_file: Path = typer.Argument(..., help="Input .csg file"),
    output_file: Path | None = typer.Argument(
        None, help="Output schematic file (default: same name with .schem extension)"
    ),
    format: str | None = typer.Option(
        None, "--format", "-f", help="Output format (default: sponge)"
    ),
) -> None:
    """Compile a .csg file into a schematic."""
    if not input_file.exists():
        _error(f"Input file not found: {input_file}")

    if input_file.suffix != ".csg":
        _error(f"Expected a .csg file, got: {input_file.suffix}")

    # Determine output path
    if output_file is None:
        output_file = input_file.with_suffix(".schem")

    # Determine output format
    if format is not None:
        output_plugin = registry.get_by_name(format)
        if output_plugin is None:
            available = ", ".join(registry.available_formats)
            _error(f"Unknown output format: '{format}'. Available: {available}")
            return
    else:
        output_plugin = registry.get_for_path(output_file)
        if output_plugin is None:
            # Default to sponge
            output_plugin = registry.get_by_name("sponge")
            if output_plugin is None:
                _error("Sponge format plugin not available", exit_code=2)
                return

    # Read and compile CSG source
    try:
        source = input_file.read_text(encoding="utf-8")
    except Exception as e:
        _error(f"Failed to read CSG file: {e}")
        return

    from schem.csg.compiler import compile_csg, CompileError

    try:
        schematic = compile_csg(source)
    except CompileError as e:
        # Show file:line:col with context
        typer.echo(f"{input_file}:{e.line}:{e.col}: {e}", err=True)
        raise typer.Exit(code=1)
    except Exception as e:
        _error(f"Internal error during compilation: {e}", exit_code=2)
        return

    # Write output
    try:
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_plugin.write(schematic, output_file)
    except NotImplementedError as e:
        _error(str(e))
        return
    except Exception as e:
        _error(f"Failed to write output: {e}", exit_code=2)
        return

    typer.echo(
        f"Compiled {input_file.name} -> {output_file.name} "
        f"({schematic.width}x{schematic.height}x{schematic.length}, "
        f"{len(schematic.palette)} block types)"
    )


@app.command()
def info(
    file: Path = typer.Argument(..., help="Schematic file to inspect"),
) -> None:
    """Display information about a schematic file."""
    if not file.exists():
        _error(f"File not found: {file}")

    plugin = registry.get_for_path(file)
    if plugin is None:
        _error(f"Cannot detect format for: {file}")
        return

    try:
        schematic = plugin.read(file)
    except NotImplementedError as e:
        _error(str(e))
        return
    except Exception as e:
        _error(f"Failed to read file: {e}", exit_code=2)
        return

    # Display info
    typer.echo(f"File: {file.name}")
    typer.echo(f"Format: {plugin.name}")
    typer.echo(f"Dimensions: {schematic.width}x{schematic.height}x{schematic.length}")
    typer.echo(f"Volume: {schematic.volume} blocks")
    typer.echo(f"Palette size: {len(schematic.palette)} block types")
    typer.echo(f"Block entities: {len(schematic.block_entities)}")
    typer.echo("")

    # Block counts
    counts = schematic.block_count()
    # Sort by count descending, skip air
    sorted_counts = sorted(
        ((name, count) for name, count in counts.items() if name != "minecraft:air"),
        key=lambda x: x[1],
        reverse=True,
    )

    if sorted_counts:
        typer.echo("Block distribution:")
        for name, count in sorted_counts[:20]:
            pct = count / schematic.volume * 100
            typer.echo(f"  {name}: {count} ({pct:.1f}%)")
        if len(sorted_counts) > 20:
            typer.echo(f"  ... and {len(sorted_counts) - 20} more types")


def _load_schematic(path: Path) -> tuple[Schematic, "FormatPlugin"]:  # noqa: F821
    """Load a schematic from a file, returning the schematic and its format plugin."""
    if not path.exists():
        _error(f"File not found: {path}")
    plugin = registry.get_for_path(path)
    if plugin is None:
        _error(f"Cannot detect format for: {path}")
        raise typer.Exit(1)  # unreachable but satisfies type checker
    try:
        schematic = plugin.read(path)
    except NotImplementedError as e:
        _error(str(e))
        raise typer.Exit(1)
    except Exception as e:
        _error(f"Failed to read file: {e}", exit_code=2)
        raise typer.Exit(2)
    return schematic, plugin


def _default_output(input_file: Path, operation: str) -> Path:
    """Generate default output path: <stem>_<operation>.<ext>"""
    return input_file.with_stem(f"{input_file.stem}_{operation}")


def _write_schematic(schematic: Schematic, output_file: Path, plugin) -> None:
    """Write a schematic to a file using the given plugin."""
    output_file.parent.mkdir(parents=True, exist_ok=True)
    try:
        plugin.write(schematic, output_file)
    except NotImplementedError as e:
        _error(str(e))
    except Exception as e:
        _error(f"Failed to write output: {e}", exit_code=2)


@app.command()
def trim(
    input_file: Path = typer.Argument(..., help="Input schematic file"),
    output_file: Path | None = typer.Argument(
        None, help="Output file (default: <input>_trimmed.<ext>)"
    ),
) -> None:
    """Remove empty air padding from a schematic."""
    schematic, plugin = _load_schematic(input_file)
    result = ops.trim(schematic)

    out = output_file if output_file is not None else _default_output(input_file, "trimmed")
    _write_schematic(result, out, plugin)

    typer.echo(
        f"Trimmed {input_file.name} "
        f"({schematic.width}x{schematic.height}x{schematic.length} -> "
        f"{result.width}x{result.height}x{result.length}) -> {out.name}"
    )


@app.command()
def crop(
    input_file: Path = typer.Argument(..., help="Input schematic file"),
    x1: int = typer.Argument(..., help="Start X coordinate"),
    y1: int = typer.Argument(..., help="Start Y coordinate"),
    z1: int = typer.Argument(..., help="Start Z coordinate"),
    x2: int = typer.Argument(..., help="End X coordinate (inclusive)"),
    y2: int = typer.Argument(..., help="End Y coordinate (inclusive)"),
    z2: int = typer.Argument(..., help="End Z coordinate (inclusive)"),
    output_file: Path | None = typer.Option(
        None, "--output", "-o", help="Output file (default: <input>_cropped.<ext>)"
    ),
) -> None:
    """Extract a sub-region from a schematic."""
    schematic, plugin = _load_schematic(input_file)
    result = ops.crop(schematic, x1, y1, z1, x2, y2, z2)

    out = output_file if output_file is not None else _default_output(input_file, "cropped")
    _write_schematic(result, out, plugin)

    typer.echo(
        f"Cropped {input_file.name} region ({x1},{y1},{z1})-({x2},{y2},{z2}) "
        f"-> {result.width}x{result.height}x{result.length} -> {out.name}"
    )


@app.command()
def merge(
    base_file: Path = typer.Argument(..., help="Base schematic file"),
    overlay_file: Path = typer.Argument(..., help="Overlay schematic file"),
    output_file: Path = typer.Argument(..., help="Output schematic file"),
    dx: int = typer.Option(0, "--dx", help="X offset for overlay"),
    dy: int = typer.Option(0, "--dy", help="Y offset for overlay"),
    dz: int = typer.Option(0, "--dz", help="Z offset for overlay"),
) -> None:
    """Merge two schematics (overlay on top of base at offset)."""
    base, base_plugin = _load_schematic(base_file)
    overlay, _ = _load_schematic(overlay_file)
    result = ops.merge(base, overlay, dx, dy, dz)

    _write_schematic(result, output_file, base_plugin)

    typer.echo(
        f"Merged {overlay_file.name} onto {base_file.name} at ({dx},{dy},{dz}) "
        f"-> {result.width}x{result.height}x{result.length} -> {output_file.name}"
    )


@app.command()
def replace(
    input_file: Path = typer.Argument(..., help="Input schematic file"),
    old_block: str = typer.Argument(..., help="Block to replace (e.g. 'stone' or 'minecraft:stone')"),
    new_block: str = typer.Argument(..., help="Replacement block"),
    output_file: Path | None = typer.Option(
        None, "--output", "-o", help="Output file (default: <input>_replaced.<ext>)"
    ),
) -> None:
    """Replace all occurrences of a block type."""
    schematic, plugin = _load_schematic(input_file)
    result = ops.replace_blocks(schematic, old_block, new_block)

    out = output_file if output_file is not None else _default_output(input_file, "replaced")
    _write_schematic(result, out, plugin)

    typer.echo(f"Replaced '{old_block}' with '{new_block}' in {input_file.name} -> {out.name}")


@app.command("rotate")
def rotate_cmd(
    input_file: Path = typer.Argument(..., help="Input schematic file"),
    axis: str = typer.Argument(..., help="Rotation axis (x, y, or z)"),
    degrees: int = typer.Argument(..., help="Rotation degrees (multiple of 90)"),
    output_file: Path | None = typer.Option(
        None, "--output", "-o", help="Output file (default: <input>_rotated.<ext>)"
    ),
) -> None:
    """Rotate a schematic (90-degree increments)."""
    schematic, plugin = _load_schematic(input_file)

    try:
        result = ops.rotate(schematic, axis, degrees)
    except ValueError as e:
        _error(str(e))
        return

    out = output_file if output_file is not None else _default_output(input_file, "rotated")
    _write_schematic(result, out, plugin)

    typer.echo(
        f"Rotated {input_file.name} {degrees}° around {axis.upper()} "
        f"-> {result.width}x{result.height}x{result.length} -> {out.name}"
    )


@app.command("mirror")
def mirror_cmd(
    input_file: Path = typer.Argument(..., help="Input schematic file"),
    axis: str = typer.Argument(..., help="Mirror axis (x, y, or z)"),
    output_file: Path | None = typer.Option(
        None, "--output", "-o", help="Output file (default: <input>_mirrored.<ext>)"
    ),
) -> None:
    """Mirror a schematic across an axis."""
    schematic, plugin = _load_schematic(input_file)

    try:
        result = ops.mirror(schematic, axis)
    except ValueError as e:
        _error(str(e))
        return

    out = output_file if output_file is not None else _default_output(input_file, "mirrored")
    _write_schematic(result, out, plugin)

    typer.echo(f"Mirrored {input_file.name} across {axis.upper()} -> {out.name}")


@app.command()
def stack(
    input_file: Path = typer.Argument(..., help="Input schematic file"),
    count: int = typer.Argument(..., help="Number of copies"),
    axis: str = typer.Argument(..., help="Axis to stack along (x, y, z)"),
    gap: int = typer.Option(0, "--gap", "-g", help="Air blocks between copies"),
    output_file: Path | None = typer.Option(
        None, "--output", "-o", help="Output file (default: <input>_stacked.<ext>)"
    ),
) -> None:
    """Tile a schematic N times along an axis."""
    schematic, plugin = _load_schematic(input_file)

    try:
        result = ops.stack(schematic, count, axis, gap)
    except ValueError as e:
        _error(str(e))
        return

    out = output_file if output_file is not None else _default_output(input_file, "stacked")
    _write_schematic(result, out, plugin)

    typer.echo(
        f"Stacked {input_file.name} {count}x along {axis.upper()} "
        f"(gap={gap}) -> {result.width}x{result.height}x{result.length} -> {out.name}"
    )


@app.command("palette")
def palette_cmd(
    input_file: Path = typer.Argument(..., help="Input schematic file"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output as JSON"),
) -> None:
    """List all block types used in a schematic."""
    schematic, plugin = _load_schematic(input_file)

    counts = schematic.block_count()

    # Exclude air from counts
    non_air_counts: dict[str, int] = {
        name: count for name, count in counts.items()
        if name not in ("minecraft:air", "minecraft:cave_air", "minecraft:void_air", "air")
    }

    # Sort by count descending
    sorted_blocks = sorted(non_air_counts.items(), key=lambda x: x[1], reverse=True)
    total_blocks = sum(non_air_counts.values())
    palette_size = len(non_air_counts)

    if json_output:
        output = {
            "file": input_file.name,
            "format": plugin.name,
            "dimensions": [schematic.width, schematic.height, schematic.length],
            "total_blocks": total_blocks,
            "palette_size": palette_size,
            "blocks": {name: count for name, count in sorted_blocks},
        }
        typer.echo(json.dumps(output, indent=2))
    else:
        typer.echo(
            f"Block palette for {input_file.name} "
            f"({palette_size} types, {total_blocks} blocks):"
        )
        for name, count in sorted_blocks:
            pct = (count / total_blocks * 100) if total_blocks > 0 else 0.0
            typer.echo(f"  {name:<40} {count:>6}  ({pct:.1f}%)")


@app.command()
def voxelize(
    input_file: Path = typer.Argument(..., help="Input 3D model file (.obj or .stl)"),
    output_file: Path | None = typer.Option(None, "--output", "-o", help="Output schematic file"),
    resolution: int = typer.Option(64, "--resolution", "-r", help="Longest axis in blocks"),
    mode: str = typer.Option("solid", "--mode", "-m", help="solid, hollow, or surface"),
    block: str | None = typer.Option(None, "--block", "-b", help="Force single block type (ignores materials)"),
    palette_type: str = typer.Option("concrete", "--palette", "-p", help="Block palette: concrete, wool, or stone"),
) -> None:
    """Convert a 3D model (OBJ/STL) into a Minecraft schematic."""
    if not input_file.exists():
        _error(f"Input file not found: {input_file}")

    suffix = input_file.suffix.lower()
    if suffix not in (".obj", ".stl"):
        _error(f"Unsupported format '{suffix}': must be .obj or .stl")

    # Parse mesh
    from schem.voxel.mesh import parse_obj, parse_stl

    if suffix == ".obj":
        mesh = parse_obj(input_file)
    else:
        mesh = parse_stl(input_file)

    if len(mesh.faces) == 0:
        _error("Mesh contains no faces")

    # Override materials if --block is specified
    if block is not None:
        # Normalize block name
        block_name = block if ":" in block else f"minecraft:{block}"
        # Replace all materials with a single forced block
        mesh.materials = {"_forced": (0.5, 0.5, 0.5)}
        mesh.face_materials = ["_forced"] * len(mesh.faces)
        # We'll map _forced -> the specified block below
        from schem.voxel.palette import map_materials

        material_mapping = {"_forced": block_name}
    else:
        from schem.voxel.palette import map_materials

        material_mapping = None

    # Voxelize
    from schem.voxel.voxelize import voxelize as do_voxelize

    try:
        grid, palette = do_voxelize(mesh, resolution, mode)
    except ValueError as e:
        _error(str(e))
        return

    # If --block was specified, remap the palette
    if block is not None and material_mapping is not None:
        block_name = material_mapping["_forced"]
        # Replace all non-air palette entries with the forced block
        for pid in list(palette.keys()):
            if pid != 0:
                palette[pid] = block_name

    # Convert numpy grid to Schematic
    height, length, width = grid.shape
    blocks = bytearray(width * height * length)

    for y in range(height):
        for z in range(length):
            for x in range(width):
                idx = y * length * width + z * width + x
                blocks[idx] = int(grid[y, z, x])

    schematic = Schematic(
        width=width,
        height=height,
        length=length,
        palette=palette,
        blocks=blocks,
    )

    # Determine output path
    if output_file is None:
        output_file = input_file.with_suffix(".schem")

    # Write using sponge format (default)
    output_plugin = registry.get_for_path(output_file)
    if output_plugin is None:
        output_plugin = registry.get_by_name("sponge")
        if output_plugin is None:
            _error("Sponge format plugin not available", exit_code=2)
            return

    try:
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_plugin.write(schematic, output_file)
    except NotImplementedError as e:
        _error(str(e))
        return
    except Exception as e:
        _error(f"Failed to write output: {e}", exit_code=2)
        return

    # Count non-air blocks
    non_air = sum(1 for b in blocks if b != 0)

    typer.echo(
        f"Voxelized {input_file.name} -> {output_file.name} "
        f"({width}x{height}x{length}, {non_air} blocks, "
        f"{len([p for p in palette.values() if p != 'minecraft:air'])} block types)"
    )


if __name__ == "__main__":
    app()
