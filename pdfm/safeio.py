"""Safe file output: never overwrite, write-then-rename, fsync.

Outputs are written to a hidden temp file in the destination folder and only
published (renamed) once every verification gate has passed. ``os.rename`` on
Windows refuses to replace an existing file, so publishing can never clobber
the user's original or an earlier result; on a name clash the next free
"name (2).pdf" is used.
"""
from __future__ import annotations

import os
import re
import secrets
from pathlib import Path

_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def clean_stem(stem: str, limit: int = 150) -> str:
    stem = _BAD.sub("_", stem).strip(" .")
    return (stem or "dokumen")[:limit]


def candidate_path(src: Path, suffix: str, out_dir: Path | None = None, ext: str = ".pdf") -> Path:
    folder = Path(out_dir) if out_dir else Path(src).parent
    return folder / f"{clean_stem(Path(src).stem + suffix)}{ext}"


def next_free(path: Path) -> Path:
    if not path.exists():
        return path
    for i in range(2, 10000):
        p = path.with_name(f"{path.stem} ({i}){path.suffix}")
        if not p.exists():
            return p
    raise FileExistsError(f"Tidak ada nama bebas untuk {path}")


def temp_sibling(final: Path) -> Path:
    final.parent.mkdir(parents=True, exist_ok=True)
    return final.parent / f".~pdfm-{secrets.token_hex(6)}.tmp"


def fsync_file(path: Path) -> None:
    # FlushFileBuffers (used by os.fsync on Windows) needs a writable handle
    fd = os.open(path, os.O_RDWR | getattr(os, "O_BINARY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish(tmp: Path, final: Path) -> Path:
    """Atomically move ``tmp`` to ``final`` (or the next free name). Never overwrites."""
    fsync_file(tmp)
    target = next_free(final)
    for _ in range(50):
        try:
            os.rename(tmp, target)  # fails if target exists -> no clobber
            return target
        except FileExistsError:
            target = next_free(target)
    raise FileExistsError(f"Gagal mempublikasikan {final}")


def discard(path: Path | None) -> None:
    if path and Path(path).exists():
        try:
            Path(path).unlink()
        except OSError:
            pass


def same_file(a: Path, b: Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False
