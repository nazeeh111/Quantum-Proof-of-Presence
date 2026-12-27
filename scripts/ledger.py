"""Require a file-backed SQLite attempt register before accessing the source."""

import os
from pathlib import Path

from qpv.core import require


def persistent_path(value):
    """Return an absolute filename. Operators still have to prevent rollback."""
    name = os.fspath(value)
    require(type(name) is str and name and "\0" not in name, "ledger filename")
    path = Path(name)
    require(
        all(
            part.lower() != ":memory:" and not part.lower().startswith("file:")
            for part in path.parts
        ),
        "ledger must be a persistent file, not an SQLite special name or URI",
    )
    require(not path.is_symlink(), "ledger cannot be a symbolic link")
    dest = path.resolve()
    require(
        dest.parent.is_dir() and (not dest.exists() or dest.is_file()),
        "ledger file and parent",
    )
    return dest


def require_array_decoder():
    """Ensure a tagged reader can run before a single attempt is reserved."""
    try:
        import numpy
    except ImportError as exc:
        raise ValueError("install NumPy before reserving this tagged plan") from exc
    require(callable(numpy.frombuffer), "missing NumPy buffer reader")
