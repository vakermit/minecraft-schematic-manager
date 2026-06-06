# CSG Language Reference

The `.csg` format is a domain-specific language for composing Minecraft structures using Constructive Solid Geometry. Write a few lines of script, compile with `schem compile`, and get a schematic file ready to load in-game.

## Syntax Overview

- **Indentation**: 4 spaces per level. Indentation defines parent-child relationships.
- **Pipes**: `|` chains modifiers left-to-right on a single line.
- **Comments**: `#` to end of line.
- **Block names**: Minecraft namespaced IDs without the `minecraft:` prefix (added automatically). Use full namespace for modded blocks (`create:brass_block`).

## Primitives

Primitives generate solid shapes. Every primitive takes a block name followed by numeric arguments.

### cube

Filled rectangular prism.

```
cube <block> <w> <h> <l>           # dimensions from origin
cube <block> <x1> <y1> <z1> <x2> <y2> <z2>  # two corners
```

Examples:
```
cube stone 5 5 5                   # 5x5x5 cube at origin
cube oak_planks 0 0 0 10 4 8      # floor from (0,0,0) to (10,4,8)
```

### sphere

Filled ellipsoid centered at origin.

```
sphere <block> <radius>            # uniform sphere
sphere <block> <rx> <ry> <rz>     # ellipsoid with separate radii
```

Examples:
```
sphere stone_bricks 5              # radius-5 sphere
sphere quartz_block 8 4 8         # wide flat ellipsoid
```

### cylinder

Filled cylinder along the Y axis.

```
cylinder <block> <radius> <height>
cylinder <block> <rx> <rz> <height>   # elliptical cross-section
```

Examples:
```
cylinder oak_log 2 10              # 10-tall, radius 2
cylinder stone_bricks 4 2 8       # elliptical column
```

### pyramid

Step pyramid with square base centered at origin.

```
pyramid <block> <base_size> <height>
```

Example:
```
pyramid sandstone 12 6             # 12-wide base, 6 blocks tall
```

### dome

Upper hemisphere (half-sphere). Useful for roofs.

```
dome <block> <radius>
dome <block> <rx> <ry> <rz>
```

Example:
```
dome prismarine 8                  # dome roof
```

### wall

Single-block-thick plane in XY (at z=0).

```
wall <block> <width> <height>
```

Example:
```
wall stone_bricks 10 5
```

### floor

Single-block-thick plane in XZ (at y=0).

```
floor <block> <width> <length>
```

Example:
```
floor oak_planks 8 8
```

## Modifiers

Modifiers transform shapes. They can appear inline (without a pipe for single-word modifiers like `hollow`) or chained with `|`.

### hollow

Remove interior blocks, leaving a shell.

```
sphere stone_bricks 5 hollow              # inline, thickness 1
sphere stone_bricks 8 | hollow 2          # with pipe, thickness 2
cylinder stone_bricks 4 10 | hollow 1
```

A block is "interior" if every neighbor within Manhattan distance of the thickness is also filled. This works correctly for convex and non-convex shapes.

### translate

Offset all blocks by (dx, dy, dz).

```
sphere stone 5 | translate 10 0 10
cube granite 3 3 3 | translate 0 5 0
```

Translates compose — nested translates accumulate their offsets.

### rotate

Rotate around an axis. **90-degree increments only** (Minecraft blocks are axis-aligned).

```
wall stone 10 5 | rotate y 90
cube oak_planks 3 1 8 | rotate x 180
```

Valid axes: `x`, `y`, `z`. Valid degrees: 0, 90, 180, 270.

### mirror

Reflect across an axis plane.

```
cube stone 5 5 5 | mirror x
wall stone_bricks 10 5 | mirror z
```

### replace

Substitute one block type for another within the shape.

```
sphere stone 5 | replace stone granite
```

## Boolean Operations

Boolean operations combine multiple children using set math on occupied positions. Children are indented below the operation.

### union

Combine all children. Overlapping positions use the last child's block.

```
union
    cube granite 0 0 0 10 2 10
    cylinder stone_bricks 3 8 | translate 5 2 5
```

### difference

Subtract all subsequent children from the first child.

```
difference
    sphere stone_bricks 8
    sphere air 6
```

This creates a hollow sphere by carving a smaller sphere out of a larger one.

### intersection

Keep only positions present in ALL children.

```
intersection
    cube stone 10 10 10
    sphere stone 7
```

This creates a "rounded cube" — only blocks that exist in both the cube and sphere remain.

## Operations with Modifiers

Boolean operations can have their own modifier chain:

```
union | translate 0 5 0
    sphere stone_bricks 3 hollow | translate 15 0 4
    difference
        cube granite 0 0 0 10 10 10
        cube granite 5 5 5 15 15 15
```

The `| translate 0 5 0` applies to the entire union result after children are combined.

## Variables

### let / use

Bind a shape (or group) to a name for reuse.

```
# Inline binding
let column = cylinder stone_bricks 2 10

# Use with modifiers
use column | translate 0 0 0
use column | translate 10 0 0
use column | translate 0 0 10
use column | translate 10 0 10
```

Block bindings (multi-line):

```
let tower =
    union
        cylinder stone_bricks 3 12
        sphere stone_bricks 4 | hollow | translate 0 12 0

use tower | translate 0 0 0
use tower | translate 20 0 0
```

Variables use copy semantics — each `use` produces an independent copy.

### repeat

Repeat a subtree N times along an axis with given spacing.

```
repeat <count> <axis> <spacing>
    <children>
```

Examples:
```
# Four columns 6 blocks apart along X
repeat 4 x 6
    cylinder stone_bricks 1 8

# Stacked floors
repeat 3 y 4
    floor oak_planks 10 10
```

## Complete Examples

### Hollow Dome on a Platform

```
union
    # Platform base
    cube stone_bricks 0 0 0 20 2 20
    # Hollow dome sitting on the platform
    sphere stone_bricks 8 8 8 | hollow 2 | translate 10 3 10
```

### Castle Tower

```
union
    # Main shaft
    cylinder stone_bricks 4 16
    # Battlements at the top
    repeat 8 y 1
        difference
            cylinder stone_bricks 5 2 | translate 0 16 0
            cylinder air 4 2 | translate 0 16 0
    # Roof dome
    dome dark_oak_planks 5 | translate 0 18 0
    # Doorway
    cube air 1 0 -4 -1 3 -4
```

### Coliseum Ring

```
let pillar =
    union
        cylinder quartz_block 1 8
        cube quartz_block 0 8 0 2 9 2

difference
    # Outer wall
    cylinder stone_bricks 20 10 | hollow 3
    # Cut entrance gaps
    cube air -2 0 -21 2 5 -18
    cube air -2 0 18 2 5 21

# Place pillars around the perimeter
repeat 8 y 1
    use pillar | rotate y 45 | translate 18 0 0
```

## Grammar (Informal)

```
program     = statement*
statement   = let | use | repeat | boolean_op | primitive
primitive   = SHAPE BLOCK NUMBER+ modifier*
boolean_op  = BOOLOP modifier* NEWLINE INDENT statement+ DEDENT
let         = "let" NAME "=" (primitive | NEWLINE INDENT statement+ DEDENT)
use         = "use" NAME modifier*
repeat      = "repeat" COUNT AXIS SPACING NEWLINE INDENT statement+ DEDENT
modifier    = PIPE? MODIFIER_NAME arg*
arg         = NUMBER | IDENTIFIER

SHAPE       = cube | sphere | cylinder | pyramid | dome | wall | floor
BOOLOP      = union | difference | intersection
MODIFIER    = hollow | translate | rotate | mirror | replace
AXIS        = x | y | z
```

## Error Messages

The compiler reports errors with file, line, and column:

```
$ schem compile broken.csg
broken.csg:5:12: Expected NUMBER, got IDENTIFIER ('stone') at line 5, col 12
```

Common errors:
- Wrong indentation (must be exactly 4 spaces per level)
- Missing block name on a primitive
- Non-90° rotation angle
- Undefined variable in `use`
