---
task: "Build schem CLI — ImageMagick of Minecraft schematics"
slug: 20260606-185035_schem-cli
project: schem
effort: deep
effort_source: classifier
phase: complete
updated: 2026-06-06T19:15:00Z
progress: 0/97
mode: interactive
started: 2026-06-06T18:50:35Z
updated: 2026-06-06T18:50:35Z
---

## Problem

Minecraft players working with schematics face a fragmented ecosystem: WorldEdit uses `.schem` (Sponge) and legacy `.schematic` (MCEdit/Structure), Create mod's Schematic Cannon uses its own NBT variant, Direwolf20's Build Gadget exports templates, and raw NBT structures exist in vanilla structure blocks. No single tool converts between all of these. Players who want to share builds across modpacks, or import from one tool into another, resort to manually loading worlds and re-capturing — tedious, error-prone, lossy. Additionally, there is no programmatic way to compose complex geometric structures (domes, arches, hollowed shapes) from primitives without a mod like RFTools Builder — and that mod doesn't exist in every modpack. A command-line tool that both converts between formats and compiles a CSG language into any format would be a force multiplier for builders.

## Vision

A single `schem` command that feels like ImageMagick for Minecraft structures: `schem convert input.schem output.nbt`, `schem compile dome.csg -o dome.schem`, `schem info large_build.schematic`. The CSG language reads like pseudocode — indentation-based, no braces, no semicolons — and produces exactly the blocks you'd expect. You write `sphere stone_bricks 10 hollow`, run `schem compile`, and load a hollow stone-brick sphere into your Create schematic cannon. Euphoric surprise: a builder writes 8 lines of CSG script and gets a structure that would take 45 minutes by hand, in any format their modpack needs.

## Out of Scope

- **No GUI.** CLI-only. Visualization comes later (maybe a voxel renderer, not now).
- **No Minecraft mod integration.** This is an external tool. It reads/writes files; it doesn't inject into game memory.
- **No world editing.** This tool operates on schematic files, not on live worlds or save files.
- **No block entity data in v1 CSG.** CSG primitives place blocks with block states but not tile entity NBT (chests with items, signs with text). Conversion preserves existing block entities.
- **No redstone simulation or connectivity validation.** Blocks are placed; whether they form a working circuit is the builder's problem.
- **No texture/resource pack awareness.** Block IDs are namespaced strings; rendering is not this tool's job.
- **No network protocol.** No server, no daemon, no API. Pure file-in file-out.

## Principles

- Fidelity over speed: a conversion that loses block data is worse than a slow conversion that preserves everything.
- The CSG language must be learnable in 5 minutes by someone who has never programmed. Indentation is the only structural mechanism.
- Format support is pluggable: adding a new format should require implementing a reader/writer pair against a common internal representation, not touching the CLI or DSL compiler.
- Hollow is a first-class concept, not a hack. Builders think in shells, not solid-then-subtract.
- Error messages must name the file, line, and what went wrong — never a raw Python traceback for user input errors.

## Constraints

- Python 3.11+ with Typer for CLI framework. No other runtime dependencies beyond pure-Python NBT parsing.
- Package name: `schem`. Entry point: `schem` command.
- All schematic formats are NBT-based at the wire level; the internal representation is a 3D block array with palette and optional block entity list.
- CSG DSL files use `.csg` extension.
- Output file format is inferred from extension unless `--format` is specified.
- Must handle schematics up to 256×256×256 blocks without OOM on a machine with 8GB RAM.
- No external service dependencies. Fully offline.
- Public repo, MIT license.
- Uses `uv` for project management (pyproject.toml, not setup.py).

## Goal

Ship a Python Typer CLI (`schem`) that converts Minecraft schematics between raw NBT structure, WorldEdit Sponge (.schem), WorldEdit legacy (.schematic), Create Schematic Cannon format, and Direwolf20 Build Gadget templates — and compiles an indentation-based CSG DSL into any of those formats. The internal representation preserves full block palette, positions, and block entity data across all conversions. The CSG compiler supports union, difference, intersection, translate, rotate, and primitive shapes (cube, sphere, cylinder, cone, pyramid) with hollow as a first-class modifier.

## Criteria

### Project Structure

- [ ] ISC-1: `pyproject.toml` exists with `[project]` name = "schem" and `[project.scripts]` schem entry point
- [ ] ISC-2: `uv sync` installs the project and `schem --help` prints usage
- [ ] ISC-3: Source layout is `src/schem/` with `__init__.py`, `cli.py`, `core/`, `formats/`, `csg/`
- [ ] ISC-4: `typer` is the only non-stdlib runtime dependency listed in pyproject.toml (besides nbt parsing)

### CLI Interface

- [ ] ISC-5: `schem convert <input> <output>` converts between any two supported formats
- [ ] ISC-6: `schem compile <input.csg> -o <output>` compiles CSG to schematic
- [ ] ISC-7: `schem info <file>` prints dimensions, block count, palette size, format detected
- [ ] ISC-8: `--format` flag on convert/compile overrides output format inference from extension
- [ ] ISC-9: Exit code 0 on success, 1 on user error (bad input), 2 on internal error
- [ ] ISC-10: User errors print a human-readable message with file path and context, not a traceback

### Internal Representation

- [ ] ISC-11: `Schematic` dataclass holds 3D numpy-free block array (palette-indexed), palette dict, dimensions, and block entity list
- [ ] ISC-12: Palette maps `int → str` where str is namespaced block ID with state (e.g., `minecraft:stone_bricks`)
- [ ] ISC-13: Block entity list preserves NBT compound data keyed by (x, y, z) position
- [ ] ISC-14: Round-trip test: load any format → save same format → byte-identical NBT payload (excluding metadata timestamps)

### Format: Raw NBT Structure (Vanilla)

- [ ] ISC-15: Reader parses vanilla structure NBT (`size`, `palette`, `blocks` tags)
- [ ] ISC-16: Writer produces valid vanilla structure NBT loadable by a structure block
- [ ] ISC-17: Preserves `nbt` compound on palette entries (block states)
- [ ] ISC-18: Handles air blocks (implicit in vanilla format — absent positions are air)

### Format: WorldEdit Sponge (.schem)

- [ ] ISC-19: Reader parses Sponge Schematic v2 format (Schematic tag, Width/Height/Length, Palette, BlockData varint array)
- [ ] ISC-20: Writer produces valid Sponge Schematic v2 loadable by WorldEdit `//schematic load`
- [ ] ISC-21: Handles varint-encoded BlockData array correctly for palettes > 127 entries
- [ ] ISC-22: Preserves BlockEntities tag with Id, Pos, and Data compounds
- [ ] ISC-23: Handles Sponge Schematic v3 format (DataVersion, Blocks compound with Data/Palette)

### Format: WorldEdit Legacy (.schematic)

- [ ] ISC-24: Reader parses MCEdit/legacy format (Blocks byte array, Data nibble array, Width/Height/Length)
- [ ] ISC-25: Writer produces valid legacy .schematic format
- [ ] ISC-26: Maps numeric block IDs to namespaced IDs via bundled ID mapping table (1.12.2 and earlier)
- [ ] ISC-27: Handles extended block IDs via AddBlocks array for IDs > 255

### Format: Create Schematic Cannon

- [ ] ISC-28: Reader parses Create mod schematic format (identifies Create-specific NBT tags)
- [ ] ISC-29: Writer produces schematic loadable by Create Schematic Cannon block
- [ ] ISC-30: Preserves Create-specific metadata (anchor position, deployment hints)

### Format: Direwolf20 Build Gadget

- [ ] ISC-31: Reader parses Direwolf20 Build Gadget template format
- [ ] ISC-32: Writer produces template loadable by Build Gadget item
- [ ] ISC-33: Handles Build Gadget's relative positioning and rotation metadata

### Format Detection

- [ ] ISC-34: Auto-detect format from file extension (`.schem` → Sponge, `.schematic` → legacy, `.nbt` → vanilla structure, `.create` → Create, `.bg` → Build Gadget)
- [ ] ISC-35: Auto-detect format from NBT root tag structure when extension is ambiguous
- [ ] ISC-36: `--format` flag accepts: `sponge`, `legacy`, `vanilla`, `create`, `buildgadget`

### CSG DSL: Lexer & Parser

- [ ] ISC-37: Lexer tokenizes indentation-based blocks (INDENT, DEDENT, NEWLINE, IDENTIFIER, NUMBER, PIPE)
- [ ] ISC-38: Parser produces an AST from valid .csg input
- [ ] ISC-39: Indentation is significant: children are indented exactly 4 spaces relative to parent
- [ ] ISC-40: Pipe operator `|` chains modifiers left-to-right on a single line
- [ ] ISC-41: Comments start with `#` and run to end of line
- [ ] ISC-42: Parse errors report line number, column, and expected vs found token

### CSG DSL: Primitives

- [ ] ISC-43: `cube <block> <x1> <y1> <z1> <x2> <y2> <z2>` produces a solid rectangular prism
- [ ] ISC-44: `sphere <block> <rx> <ry> <rz>` produces a solid ellipsoid centered at origin
- [ ] ISC-45: `cylinder <block> <radius> <height> [axis]` produces a solid cylinder (default Y axis)
- [ ] ISC-46: `cone <block> <radius> <height> [axis]` produces a solid cone
- [ ] ISC-47: `pyramid <block> <base_size> <height>` produces a solid step pyramid
- [ ] ISC-48: `line <block> <x1> <y1> <z1> <x2> <y2> <z2>` produces a 1-block-wide line (Bresenham)
- [ ] ISC-49: `fill <block> <x1> <y1> <z1> <x2> <y2> <z2>` is alias for cube (familiar to MC players)

### CSG DSL: Modifiers

- [ ] ISC-50: `hollow [thickness]` modifier removes interior of a shape, leaving a shell (default thickness 1)
- [ ] ISC-51: `translate <dx> <dy> <dz>` modifier offsets all blocks in the subtree
- [ ] ISC-52: `rotate <axis> <degrees>` modifier rotates subtree (90° increments only in v1)
- [ ] ISC-53: `mirror <axis>` modifier reflects subtree across an axis
- [ ] ISC-54: `replace <old_block> <new_block>` modifier substitutes blocks in subtree

### CSG DSL: Boolean Operations

- [ ] ISC-55: `union` combines all children — overlapping positions use last-child-wins
- [ ] ISC-56: `difference` subtracts all children after the first from the first child
- [ ] ISC-57: `intersection` keeps only positions present in ALL children

### CSG DSL: Variables and Reuse

- [ ] ISC-58: `let <name> = <primitive-or-operation>` binds a name to a subtree for reuse
- [ ] ISC-59: `use <name>` references a previously defined subtree (copy semantics)
- [ ] ISC-60: `repeat <count> <axis> <spacing>` repeats subtree N times along axis with given spacing

### CSG Compiler

- [ ] ISC-61: Compiler evaluates AST into a `Schematic` internal representation
- [ ] ISC-62: Boolean operations resolve at the voxel level (set operations on occupied positions)
- [ ] ISC-63: Hollow modifier operates correctly on any shape (erodes interior by thickness)
- [ ] ISC-64: Translate composes — nested translates accumulate offsets
- [ ] ISC-65: Rotate snaps to 90° grid; non-90° values produce a clear error message
- [ ] ISC-66: Resulting schematic has a minimal bounding box (no unnecessary air padding)
- [ ] ISC-67: Palette is deduplicated — each unique block state appears exactly once
- [ ] ISC-68: Compilation of a 64×64×64 solid cube completes in < 5 seconds on Apple M-series

### Error Handling

- [ ] ISC-69: Missing input file prints "File not found: <path>" and exits 1
- [ ] ISC-70: Unsupported format prints "Unknown format: <ext>. Supported: sponge, legacy, vanilla, create, buildgadget" and exits 1
- [ ] ISC-71: CSG syntax error prints file, line, column, the offending line, and a caret pointing to the error position
- [ ] ISC-72: CSG undefined variable prints "Undefined: '<name>' at line N. Did you mean: <suggestion>?" when a close match exists
- [ ] ISC-73: Conversion between formats with incompatible features prints a warning (not error) listing what was lost

### Testing

- [ ] ISC-74: pytest suite exists with ≥80% line coverage on src/schem/
- [ ] ISC-75: Round-trip tests for each format: generate → write → read → compare internal representation
- [ ] ISC-76: CSG compiler tests for each primitive shape producing expected block positions
- [ ] ISC-77: CSG compiler tests for each boolean operation (union, difference, intersection)
- [ ] ISC-78: CSG compiler tests for hollow modifier at various thicknesses
- [ ] ISC-79: CSG parser tests for error reporting (line number, column accuracy)
- [ ] ISC-80: Integration tests: `schem convert` and `schem compile` via subprocess with real files
- [ ] ISC-81: Fixture files for each format included in `tests/fixtures/`

### Documentation

- [ ] ISC-82: README.md with installation, quick-start, supported formats table, and CSG language reference
- [ ] ISC-83: CSG language reference section documents every primitive, modifier, and operation with examples
- [ ] ISC-84: `schem --help`, `schem convert --help`, `schem compile --help`, `schem info --help` all produce useful output
- [ ] ISC-85: CONTRIBUTING.md documents how to add a new format (implement Reader + Writer against FormatPlugin protocol)

### Plugin Architecture

- [ ] ISC-86: `FormatPlugin` protocol defines `read(path) → Schematic` and `write(schematic, path) → None`
- [ ] ISC-87: Format registry maps format names and extensions to plugin instances
- [ ] ISC-88: Adding a new format requires only: create a new file in `src/schem/formats/`, implement FormatPlugin, register in `__init__.py`
- [ ] ISC-89: Format detection uses registry — no hardcoded if/elif chains in CLI code

### Performance

- [ ] ISC-90: Convert a 128×128×128 schematic between Sponge and vanilla in < 10 seconds
- [ ] ISC-91: Memory usage for a 256×256×256 schematic stays under 4GB
- [ ] ISC-92: Palette-indexed storage (not per-block string) keeps memory proportional to volume not unique-block-count × volume

### Anti-criteria

- [ ] ISC-93: Anti: `schem convert` never silently drops blocks — if a block ID has no mapping, it either maps to a placeholder or warns
- [ ] ISC-94: Anti: CSG compiler never produces blocks at negative coordinates in the output schematic
- [ ] ISC-95: Anti: No Python traceback ever reaches the user for valid-but-unsupported input
- [ ] ISC-96: Anti: Conversion never mutates the input file
- [ ] ISC-97: Anti: `hollow` on a 1-block-thick shape does not produce an empty schematic — it warns and returns the original

## Test Strategy

| ISC | Type | Check | Threshold | Tool |
|-----|------|-------|-----------|------|
| ISC-1 | file-check | pyproject.toml contains [project] name and scripts | exists + content match | `grep` |
| ISC-2 | command | `uv sync && schem --help` | exit 0 + output contains "Usage" | `bash` |
| ISC-3 | tree | src/schem/ directory structure | all dirs present | `find` |
| ISC-5–10 | integration | CLI subprocess calls with fixture files | expected exit code + output | `pytest` subprocess |
| ISC-11–13 | unit | Schematic dataclass construction and field access | assertion pass | `pytest` |
| ISC-14 | round-trip | load → save → load → compare | equality assertion | `pytest` |
| ISC-15–36 | unit+integration | Format reader/writer tests with fixture NBT files | byte comparison / field comparison | `pytest` |
| ISC-37–42 | unit | Lexer and parser tests with .csg input strings | AST structure match | `pytest` |
| ISC-43–60 | unit | Primitive/modifier/operation output block positions | set comparison | `pytest` |
| ISC-61–68 | integration | Full compile pipeline from .csg to Schematic | field assertions + timing | `pytest` |
| ISC-69–73 | integration | CLI with bad input files | stderr content + exit code | `pytest` subprocess |
| ISC-74 | coverage | `pytest --cov` | ≥80% | `pytest-cov` |
| ISC-86–89 | unit | FormatPlugin protocol, registry lookup | isinstance + registration | `pytest` |
| ISC-90–92 | benchmark | timed conversion, memory profiling | threshold assertions | `pytest` + `tracemalloc` |
| ISC-93–97 | negative | Specific forbidden behaviors with crafted inputs | absence assertions | `pytest` |

## Features

| Name | Description | Satisfies | Depends On | Parallelizable |
|------|-------------|-----------|------------|----------------|
| project-scaffold | pyproject.toml, directory structure, CLI entry point | ISC-1,2,3,4 | — | yes |
| internal-repr | Schematic dataclass, palette, block entities | ISC-11,12,13,14 | — | yes |
| format-plugin-arch | FormatPlugin protocol, registry, detection | ISC-86,87,88,89,34,35,36 | internal-repr | yes |
| format-vanilla | Raw NBT structure reader/writer | ISC-15,16,17,18 | format-plugin-arch | yes |
| format-sponge | WorldEdit Sponge .schem reader/writer (v2+v3) | ISC-19,20,21,22,23 | format-plugin-arch | yes |
| format-legacy | WorldEdit legacy .schematic reader/writer | ISC-24,25,26,27 | format-plugin-arch | yes |
| format-create | Create Schematic Cannon reader/writer | ISC-28,29,30 | format-plugin-arch | yes |
| format-buildgadget | Direwolf20 Build Gadget reader/writer | ISC-31,32,33 | format-plugin-arch | yes |
| cli-convert | `schem convert` command with format detection | ISC-5,8,9,10 | format-plugin-arch | no |
| cli-info | `schem info` command | ISC-7 | format-plugin-arch | yes |
| csg-lexer | Indentation-based tokenizer | ISC-37,39,40,41 | — | yes |
| csg-parser | AST generation from token stream | ISC-38,42 | csg-lexer | no |
| csg-primitives | Shape generators (cube, sphere, cylinder, cone, pyramid, line, fill) | ISC-43,44,45,46,47,48,49 | csg-parser, internal-repr | yes |
| csg-modifiers | hollow, translate, rotate, mirror, replace | ISC-50,51,52,53,54 | csg-primitives | yes |
| csg-booleans | union, difference, intersection | ISC-55,56,57 | csg-primitives | yes |
| csg-variables | let/use bindings, repeat | ISC-58,59,60 | csg-parser | yes |
| csg-compiler | AST → Schematic evaluation pipeline | ISC-61,62,63,64,65,66,67,68 | csg-primitives, csg-modifiers, csg-booleans, csg-variables | no |
| cli-compile | `schem compile` command | ISC-6,8,9,10 | csg-compiler, format-plugin-arch | no |
| error-handling | User-facing error messages, exit codes | ISC-69,70,71,72,73 | cli-convert, cli-compile | no |
| test-suite | pytest with fixtures and coverage | ISC-74,75,76,77,78,79,80,81 | all features | no |
| documentation | README, CSG reference, --help, CONTRIBUTING | ISC-82,83,84,85 | all features | yes |
| performance | Memory-efficient storage, benchmark validation | ISC-90,91,92 | internal-repr, csg-compiler | yes |
| anti-criteria-validation | Negative tests for all Anti: ISCs | ISC-93,94,95,96,97 | all features | yes |

## Decisions

- 2026-06-06: Chose indentation-based DSL over POVRay brace syntax — user asked for Python-style indentation explicitly. The pipe operator `|` for inline modifiers is a compromise: keeps single-line expressions readable while preserving indentation for nesting.
- 2026-06-06: `numpy` excluded from constraints — pure Python array (list of lists or bytearray) keeps dependencies minimal. If performance becomes an issue, numpy can be added as optional accelerator later.
- 2026-06-06: `uv` over `poetry` or `setuptools` — aligns with modern Python packaging and Troy's existing tooling.
- 2026-06-06: Hollow as first-class modifier rather than `difference(solid, scaled_solid)` — user explicitly said "handle hollow better" than the subtract pattern. The modifier approach is more intuitive for builders.
- 2026-06-06: 90° rotation only in v1 — Minecraft blocks are axis-aligned; arbitrary rotation requires block-state rotation tables (stairs, logs, etc.) which is a v2 concern.

## Changelog

*(Empty — populated during LEARN phase)*

## Verification

*(Empty — populated during VERIFY phase)*
