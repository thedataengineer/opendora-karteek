"""Verify independently registered sprint reviews against a controlled artifact store."""
import hashlib
import json
import re
from pathlib import Path


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate field in sprint snapshot or evidence record")
        result[key] = value
    return result


def verified_checks(directory, snapshot):
    """An external publisher pins the complete snapshot and each approved artifact."""
    if directory is None:
        return set()
    root = Path(directory).resolve(strict=True)
    if not root.is_dir() or root.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("trusted evidence must be a directory outside the checkout")
    binding = root / (hashlib.sha256(snapshot).hexdigest() + ".json")
    if binding.is_symlink():
        raise ValueError("evidence record cannot be a symlink")
    if not binding.exists():
        return set()
    checks = json.loads(binding.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    if not isinstance(checks, dict):
        raise ValueError("expected check IDs mapped to artifact SHA-256 values")
    for code, digest in checks.items():
        if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError(f"{code} invalid artifact digest")
        artifact = root / digest
        if artifact.is_symlink() or not artifact.is_file() or not artifact.stat().st_size:
            raise ValueError(f"{code} missing or empty trusted artifact")
        actual = hashlib.sha256()
        with artifact.open("rb") as stream:
            for block in iter(lambda: stream.read(65536), b""):
                actual.update(block)
        if actual.hexdigest() != digest:
            raise ValueError(f"{code} artifact digest mismatch")
    return set(checks)
