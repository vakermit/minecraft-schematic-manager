# Contributing

## Development Setup

```bash
git clone <repo-url>
cd schematic_manager
uv sync
uv pip install -e ".[dev]"
```

Run tests:

```bash
uv run pytest
uv run pytest --cov=schem  # with coverage
```

## Project Layout

```
src/schem/
├── cli.py              # Entry point — Typer commands
├── core/
│   ├── schematic.py    # Schematic dataclass (the universal IR)
│   └── types.py        # BlockState, BlockEntity
├── formats/
│   ├── __init__.py     # FormatPlugin protocol + registry
│   ├── vanilla.py      # .nbt
│   ├── sponge.py       # .schem
│   ├── legacy.py       # .schematic
│   ├── create.py       # .create (wraps vanilla)
│   └── buildgadget.py  # .bg and .bgcp
└── csg/
    ├── lexer.py        # Tokenizer (INDENT/DEDENT/PIPE/etc.)
    ├── parser.py       # Recursive descent → AST
    ├── ast_nodes.py    # Node types
    ├── compiler.py     # AST evaluator → Schematic
    ├── primitives.py   # Shape generators
    ├── modifiers.py    # Transform functions
    └── operations.py   # Boolean set operations
```

## Adding a Format

See [doc/formats.md](formats.md) for the full protocol spec. Short version:

1. Create `src/schem/formats/yourformat.py`
2. Implement `read()`, `write()`, `detect()` with `name` and `extensions` attributes
3. Register in `formats/__init__.py`
4. Add tests in `tests/test_formats.py`

## Adding a CSG Primitive

1. Add the generator function to `src/schem/csg/primitives.py` — it takes `args: list[int]` and returns `set[tuple[int, int, int]]`
2. Register in the `generators` dict inside `generate_primitive()`
3. Add to `PRIMITIVES` set in `src/schem/csg/parser.py`
4. Add tests in `tests/test_csg_compiler.py`
5. Document in `doc/csg-language.md`

## Adding a CSG Modifier

1. Add the function to `src/schem/csg/modifiers.py`
2. Add a case to `apply_modifier()` in the same file
3. Add to `MODIFIERS` set in `src/schem/csg/parser.py`
4. Add tests
5. Document

## Code Style

- Python 3.11+ type hints throughout
- No runtime dependencies beyond `typer` and `nbtlib`
- Error messages are user-facing: include file path, context, suggestion
- No raw tracebacks for user input errors

## Testing

- Unit tests for each module (`test_schematic.py`, `test_csg_lexer.py`, etc.)
- Integration tests via `CliRunner` in `test_cli.py`
- Format round-trip tests: write → read → assert equal
- CSG tests: compile → check block positions

Test fixtures go in `tests/fixtures/`. Real schematic files from the wild are welcome as test cases.
