# schem

The ImageMagick of Minecraft schematics — convert, compose, and compile.

`schem` is a command-line tool that converts between every major Minecraft schematic format and includes a CSG (Constructive Solid Geometry) language for building complex structures from simple primitives.

## Installation

```bash
uv pip install -e .
```

With dev dependencies (pytest, coverage):

```bash
uv pip install -e ".[dev]"
```

## Quick Start

```bash
# Convert a WorldEdit schematic to vanilla structure format
schem convert my_build.schem my_build.nbt

# Compile a CSG script into a schematic
schem compile castle.csg castle.schem

# Inspect any schematic file
schem info my_build.schem
```

## Supported Formats

| Format | Extension | Name | Description |
|--------|-----------|------|-------------|
| Vanilla Structure | `.nbt` | `vanilla` | Minecraft structure block format (1.13+) |
| Sponge Schematic | `.schem` | `sponge` | WorldEdit Sponge v2/v3 |
| Legacy Schematic | `.schematic` | `legacy` | MCEdit / pre-1.13 WorldEdit |
| Create | `.create` | `create` | Create mod Schematic Cannon |
| BuildingGadgets2 Template | `.bg` | `buildgadget` | Direwolf20 BuildingGadgets2 templates |
| BuildingGadgets2 Copy/Paste | `.bgcp` | `bg-copypaste` | BuildingGadgets2 Copy-Paste Gadget |

All formats convert freely to/from each other through a shared internal representation.

## Commands

### `schem convert`

Convert between any two supported formats.

```bash
schem convert input.schematic output.schem
schem convert input.nbt output.bg --format buildgadget
```

Format is auto-detected from file extension. Use `--format` to override.

### `schem compile`

Compile a `.csg` file into any schematic format.

```bash
schem compile design.csg                    # outputs design.schem (default)
schem compile design.csg output.nbt         # explicit output path
schem compile design.csg out.bg --format buildgadget
```

### `schem info`

Display metadata about a schematic file.

```bash
schem info castle.schem
```

Output:
```
File: castle.schem
Format: sponge
Dimensions: 45x32x38
Volume: 54720 blocks
Palette size: 12 block types
Block entities: 3

Block distribution:
  minecraft:stone_bricks: 8420 (15.4%)
  minecraft:oak_planks: 3200 (5.8%)
  ...
```

### `schem voxelize`

Convert a 3D model (OBJ or STL) into a Minecraft schematic.

```bash
schem voxelize dragon.obj -o dragon.schem -r 128 --mode solid
schem voxelize helmet.stl -o helmet.schem -r 32 --mode hollow --palette wool
schem voxelize spaceship.obj -r 64 --block diamond_block
```

Options:
- `-r, --resolution` — Longest axis in blocks (default: 64)
- `-m, --mode` — `solid` (filled), `hollow` (shell), or `surface` (mesh faces only)
- `-b, --block` — Force a single block type, ignoring materials
- `-p, --palette` — Color mapping palette: `concrete` (default), `wool`, or `stone`

OBJ files with `.mtl` materials are automatically mapped to the nearest Minecraft block color.

### `schem trim`

Remove empty air padding around a build.

```bash
schem trim my_build.schem -o my_build_trimmed.schem
```

### `schem crop`

Extract a sub-region by coordinates.

```bash
schem crop my_build.schem 0 0 0 15 10 15 -o section.schem
```

### `schem merge`

Overlay one schematic onto another at an offset.

```bash
schem merge base.schem addition.schem merged.schem --dx 5 --dy 0 --dz 5
```

### `schem replace`

Substitute one block type for another.

```bash
schem replace my_build.schem stone granite -o reblocked.schem
```

### `schem rotate`

Rotate in 90-degree increments around an axis.

```bash
schem rotate my_build.schem y 90 -o rotated.schem
```

### `schem mirror`

Reflect across an axis plane.

```bash
schem mirror my_build.schem x -o flipped.schem
```

## CSG Language Reference

The `.csg` format is a domain-specific language for building Minecraft structures programmatically. It uses indentation for nesting (4 spaces) and pipes (`|`) for modifier chains.

See [doc/csg-language.md](doc/csg-language.md) for the complete reference.

### Quick Example

```
# A watchtower: cylinder base with hollow dome roof
union
    cylinder stone_bricks 4 12
    sphere stone_bricks 5 | hollow | translate 0 12 0
    # Entrance
    cube air 1 0 -4 -1 2 -4
```

```bash
schem compile watchtower.csg watchtower.schem
```

## Architecture

```
src/schem/
├── cli.py           # Typer CLI (all commands)
├── core/
│   ├── schematic.py # Internal representation (Schematic dataclass)
│   ├── operations.py # trim, crop, merge, replace, rotate, mirror
│   └── types.py     # BlockState, BlockEntity types
├── formats/
│   ├── __init__.py  # FormatPlugin protocol + FormatRegistry
│   ├── vanilla.py   # .nbt reader/writer
│   ├── sponge.py    # .schem reader/writer (Sponge v2/v3)
│   ├── legacy.py    # .schematic reader/writer
│   ├── create.py    # Create mod (delegates to vanilla + filters)
│   └── buildgadget.py  # BG2 template + copy/paste formats
├── voxel/
│   ├── mesh.py      # OBJ/STL parsers + Mesh dataclass
│   ├── voxelize.py  # Triangle-AABB SAT rasterizer + fill algorithms
│   └── palette.py   # Color → Minecraft block mapping (52 blocks)
└── csg/
    ├── lexer.py     # Indentation-based tokenizer
    ├── parser.py    # Recursive descent → AST
    ├── ast_nodes.py # AST node types
    ├── compiler.py  # AST → Schematic evaluator
    ├── primitives.py # Shape generators
    ├── modifiers.py # hollow, translate, rotate, mirror, replace
    └── operations.py # union, difference, intersection
```

### Adding a New Format

1. Create `src/schem/formats/myformat.py`
2. Implement the `FormatPlugin` protocol:
   ```python
   class MyFormat:
       name: str = "myformat"
       extensions: list[str] = ["mf"]

       def read(self, path: Path) -> Schematic: ...
       def write(self, schematic: Schematic, path: Path) -> None: ...
       def detect(self, path: Path) -> bool: ...
   ```
3. Register in `src/schem/formats/__init__.py`:
   ```python
   from schem.formats.myformat import MyFormat
   registry.register(MyFormat())
   ```

That's it. The CLI picks it up automatically via the registry.

## Development

```bash
# Run tests
uv run pytest

# Run tests with coverage
uv run pytest --cov=schem

# Run a specific test file
uv run pytest tests/test_csg_compiler.py -v
```

## Disclaimer

This software is provided "as is", without warranty of any kind. It is not affiliated with or endorsed by Mojang, Microsoft, or any mod author. Schematic files produced by this tool may not load correctly in all Minecraft versions or mod configurations. Always back up your worlds before importing schematics. Use at your own risk.

## License

MIT — see [LICENSE](LICENSE).
