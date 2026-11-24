#!/usr/bin/env python3
"""Build and verify bzip2 copies of maps and files from downloadlists."""

from __future__ import annotations

import bz2
import hashlib
from pathlib import Path, PurePosixPath
import shutil

ROOT = Path(__file__).resolve().parent.parent


def sources_from_downloadlists() -> set[Path]:
    sources: set[Path] = set()

    for list_path in sorted((ROOT / "downloadlists").glob("*.lst")):
        for line_number, raw_line in enumerate(
            list_path.read_text(encoding="utf-8-sig").splitlines(), start=1
        ):
            entry = raw_line.strip().strip('"').strip()
            if not entry or entry.startswith((";", "//")):
                continue

            relative = PurePosixPath(entry.replace("\\", "/"))
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError(
                    f"Unsafe path in {list_path}:{line_number}: {entry!r}"
                )

            source = ROOT.joinpath(*relative.parts)
            if not source.is_file():
                raise FileNotFoundError(
                    f"Missing file from {list_path.name}:{line_number}: {source}"
                )
            sources.add(source)

    return sources


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compressed_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with bz2.open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compress(source: Path) -> tuple[int, int]:
    target = source.with_name(source.name + ".bz2")
    temporary = target.with_name(target.name + ".tmp")

    try:
        with source.open("rb") as input_file, bz2.open(
            temporary, "wb", compresslevel=9
        ) as output_file:
            shutil.copyfileobj(input_file, output_file, length=1024 * 1024)

        source_hash = file_hash(source)
        if compressed_hash(temporary) != source_hash:
            raise RuntimeError(f"Verification failed: {target}")

        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)

    relative = target.relative_to(ROOT)
    print(
        f"OK {relative.as_posix()} "
        f"({source.stat().st_size:,} -> {target.stat().st_size:,} bytes)"
    )
    return source.stat().st_size, target.stat().st_size


def main() -> None:
    sources = set((ROOT / "maps").glob("*.bsp"))
    sources.update(sources_from_downloadlists())

    if not sources:
        raise SystemExit("No maps or downloadlist entries found.")

    total_source = 0
    total_compressed = 0
    for source in sorted(sources):
        source_size, compressed_size = compress(source)
        total_source += source_size
        total_compressed += compressed_size

    print(
        f"\nBuilt and verified {len(sources)} files: "
        f"{total_source:,} -> {total_compressed:,} bytes "
        f"({total_compressed / total_source:.1%} of original size)."
    )


if __name__ == "__main__":
    main()
