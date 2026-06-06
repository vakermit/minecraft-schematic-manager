# Schematic Format Reference

Technical documentation for each supported format. Useful for contributors implementing new formats or debugging conversion issues.

## Internal Representation

All formats convert to/from a shared `Schematic` dataclass:

```python
@dataclass
class Schematic:
    width: int          # X dimension
    height: int         # Y dimension
    length: int         # Z dimension
    palette: dict[int, str]    # index → "minecraft:stone_bricks[facing=north]"
    blocks: bytearray          # palette-indexed, YZX order
    block_entities: dict[tuple[int, int, int], dict]  # pos → NBT data
```

Block array index formula: `y * length * width + z * width + x`

Palette entries are full namespaced block state strings including properties in bracket notation.

---

## Vanilla Structure (.nbt)

**Format name:** `vanilla`
**Extension:** `.nbt`
**Compression:** gzip
**Used by:** Structure blocks, vanilla data packs

### NBT Structure

```
Root (Compound)
├── DataVersion: Int
├── size: List[Int] — [width, height, length]
├── palette: List[Compound]
│   └── [index]
│       ├── Name: String — "minecraft:stone_bricks"
│       └── Properties: Compound (optional)
│           └── <property>: String — e.g., "facing": "north"
└── blocks: List[Compound]
    └── [entry]
        ├── pos: List[Int] — [x, y, z]
        ├── state: Int — palette index
        └── nbt: Compound (optional) — block entity data
```

### Notes

- Air blocks are implicit — positions not listed in `blocks` are air.
- On write, `schem` skips air positions to minimize file size.
- `DataVersion` is set to 3700 (1.20.4) on write.

---

## WorldEdit Sponge Schematic (.schem)

**Format name:** `sponge`
**Extension:** `.schem`
**Compression:** gzip
**Used by:** WorldEdit, FAWE, Litematica (export)

### NBT Structure (v2)

```
Schematic (Compound)
├── Version: Int — 2
├── DataVersion: Int
├── Width: Short
├── Height: Short
├── Length: Short
├── Palette: Compound
│   └── "<block_state_string>": Int — maps state string to ID
├── PaletteMax: Int
├── BlockData: ByteArray — varint-encoded palette indices
├── BlockEntities: List[Compound]
│   └── [entry]
│       ├── Id: String — block entity type
│       ├── Pos: IntArray — [x, y, z]
│       └── <data fields>
└── Metadata: Compound (optional)
```

### Varint Encoding

`BlockData` uses variable-length integers to support palettes larger than 127 entries:
- Values 0-127: single byte
- Values 128+: continuation bit (MSB) set, next byte continues

Index order: `(y * length + z) * width + x`

### Sponge v3

Same structure with minor additions:
- `Blocks` compound wraps `Data` (byte array) and `Palette`
- Biome support via `Biomes` compound

---

## WorldEdit Legacy (.schematic)

**Format name:** `legacy`
**Extension:** `.schematic`
**Compression:** gzip
**Used by:** MCEdit, WorldEdit (pre-1.13), Schematica

### NBT Structure

```
Schematic (Compound)
├── Width: Short
├── Height: Short
├── Length: Short
├── Materials: String — "Alpha"
├── Blocks: ByteArray — numeric block IDs (low 8 bits)
├── Data: ByteArray — 4-bit metadata per block
├── AddBlocks: ByteArray (optional) — high 4 bits for IDs > 255
├── Entities: List[Compound]
└── TileEntities: List[Compound]
```

### Block ID Encoding

- `Blocks[i]`: low 8 bits of the block ID (0-255)
- `AddBlocks[i/2]`: high 4 bits for extended IDs
  - Even index: `(AddBlocks[i>>1] & 0x0F) << 8`
  - Odd index: `(AddBlocks[i>>1] & 0xF0) << 4`
- Maximum block ID: 4095

### Numeric → Namespaced Mapping

Legacy format uses numeric IDs (e.g., 1 = stone, 4 = cobblestone). `schem` includes a bundled mapping table from 1.12.2 IDs to modern namespaced names.

Index order: `(y * length + z) * width + x`

---

## Create Mod (.create)

**Format name:** `create`
**Extension:** `.create`
**Compression:** gzip
**Used by:** Create mod Schematic Cannon, Schematic & Quill item

### Format Details

Create uses **standard vanilla StructureTemplate format** — the same NBT structure as `.nbt` files. The only differences are post-processing filters applied during export:

1. **Structure Void → Air**: `minecraft:structure_void` blocks are replaced with `minecraft:air`
2. **Super Glue filtering**: Super Glue entities are stripped from the entity list

### Implementation

`schem`'s Create format is a thin wrapper around the vanilla format. On write, it filters Structure Void from the palette before delegating to the vanilla writer. On read, it's identical to vanilla.

---

## BuildingGadgets2 Template (.bg)

**Format name:** `buildgadget`
**Extension:** `.bg`
**Compression:** gzip
**Used by:** BuildingGadgets2 Building Gadget, Template Manager

### NBT Structure

```
Root (Compound)
├── blockstatemap: List[Compound] — deduplicated palette
│   └── [index]
│       ├── Name: String
│       └── Properties: Compound (optional)
└── stateposlist: List[Compound] — non-air blocks
    └── [entry]
        ├── pos: Long — packed BlockPos
        └── state: Int — palette index
```

### BlockPos Packing

Positions are packed into a 64-bit long using Minecraft's `BlockPos.asLong()`:

```
bits [63:38] = x (26 bits, signed)
bits [37:12] = z (26 bits, signed)
bits [11:0]  = y (12 bits, signed)
```

Encoding: `((x & 0x3FFFFFF) << 38) | ((z & 0x3FFFFFF) << 12) | (y & 0xFFF)`

---

## BuildingGadgets2 Copy/Paste (.bgcp)

**Format name:** `bg-copypaste`
**Extension:** `.bgcp`
**Compression:** gzip
**Used by:** BuildingGadgets2 Copy-Paste Gadget, Cut-Paste Gadget

### NBT Structure

```
Root (Compound)
├── blockstatemap: List[Compound] — deduplicated palette
│   └── [index]
│       ├── Name: String
│       └── Properties: Compound (optional)
├── statelist: IntArray — one palette index per AABB position
├── startpos: Compound
│   ├── X: Int
│   ├── Y: Int
│   └── Z: Int
└── endpos: Compound
    ├── X: Int
    ├── Y: Int
    └── Z: Int
```

### Position Derivation

Unlike the template format (which stores explicit positions), the copy/paste format derives positions by iterating the bounding box in XZY order (X increments fastest, then Z, then Y). Each entry in `statelist` corresponds to the next position in this iteration.

- Value `-1`: air (empty position)
- Value `0+`: index into `blockstatemap`

### World Save Wrapper

In BG2's world save data, copy/paste templates are wrapped under a `copypaste` list tag with UUID identifiers:

```
Root (Compound)
└── copypaste: List[Compound]
    └── [entry]
        ├── uuid: String — gadget UUID
        └── stateposlist: Compound — contains blockstatemap, statelist, startpos, endpos
```

`schem` handles both the raw format and the wrapper format on read.

---

## Adding a New Format

Implement the `FormatPlugin` protocol:

```python
from typing import Protocol, runtime_checkable
from pathlib import Path
from schem.core.schematic import Schematic

@runtime_checkable
class FormatPlugin(Protocol):
    name: str
    extensions: list[str]

    def read(self, path: Path) -> Schematic: ...
    def write(self, schematic: Schematic, path: Path) -> None: ...
    def detect(self, path: Path) -> bool: ...
```

### Requirements

- `read()`: Parse the file and return a `Schematic` with all blocks, palette, and block entities populated.
- `write()`: Serialize a `Schematic` to the file format. Create parent directories if needed.
- `detect()`: Return `True` if the file appears to be this format (sniff magic bytes or root tags). Return `False` on any error.
- `name`: Unique string used with `--format` flag.
- `extensions`: List of file extensions (without dots) that route to this format.

### Registration

Add to `src/schem/formats/__init__.py`:

```python
from schem.formats.myformat import MyFormat
registry.register(MyFormat())
```

The CLI, `schem info`, and format detection all use the registry — no other code changes needed.
