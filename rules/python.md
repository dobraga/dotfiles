---
description: Python code standards. Apply as defaults on greenfield code; on edits to existing codebases, match surrounding repo idiom.
paths: ["**/*.py"]
---

# Python Code Standards

## Scope
- **Greenfield:** apply the defaults below.
- **Edits to existing codebases:** match the surrounding repo's idioms, tooling, and conventions.

## File Structure (Intent-First)
Files read top-to-bottom: abstract → concrete.
1. **Entry point first** — `main()`, CLI handler, or primary callable at the top.
2. **Public API** — public functions and classes below the entry point.
3. **Private helpers** — `_helpers` and utilities at the bottom.

## Defaults
- **Tooling:** use `uv` (`uv run`) for environments, dependencies, and running scripts.
- **Paths:** prefer `pathlib.Path` over `os.path`.
- **Logging:** prefer `logging` (`INFO` / `DEBUG`) over `print()`.
- **Typing:** annotate args and return types using modern built-in syntax (`list[str]`, `str | None`); import from `typing` only for constructs not in builtins (e.g., `Protocol`, `TypedDict`, `Annotated`).
- **Boundaries & config:** use `pydantic` models at external data boundaries and `pydantic-settings` for config/env vars.
- **Standalone scripts with deps:** use PEP 723 inline metadata (`# /// script`) and run with `uv run script.py`:

```python
# /// script
# requires-python = ">=3.11"
# dependencies = ["requests", "rich"]
# ///
```
