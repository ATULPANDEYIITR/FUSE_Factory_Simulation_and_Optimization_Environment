# Contributing to FUSE

## Development setup

- Python 3.11 or newer is required for the simulation engine.
- CMake 3.20+ and a C++17 compiler are required only for the native reference target.
- The Python application and its tests use only the standard library.

## Verification

```bash
python -m unittest discover -s tests -v
python -m compileall -q fuse tests main.py
cmake -S . -B build
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

## Change guidelines

- Keep simulation behavior deterministic and document assumptions that affect metrics.
- Validate all external scenario data at the boundary; do not silently coerce invalid input.
- Add tests for new dispatch, timing, scheduling, and metric behavior.
- Keep runtime dependencies at zero unless a concrete requirement justifies a dependency.
- Use Conventional Commit messages and update `CHANGELOG.md` for user-visible changes.
