import hashlib
import json
import re
from pathlib import Path

NAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*(@[A-Za-z0-9_-]+)?$")
EXCLUDED_DIRS = {".git", ".pytest_cache", ".mypy_cache", ".ruff_cache", "__pycache__"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def package_files(root):
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError(f"Plugin root is not a directory: {root}")
    for path in sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix()):
        relative = path.relative_to(root)
        if any(part in EXCLUDED_DIRS for part in relative.parts):
            continue
        if path.is_symlink() and not path.resolve().is_relative_to(root):
            raise ValueError(f"Package link escapes plugin root: {relative.as_posix()}")
        if path.is_file() and path.suffix not in EXCLUDED_SUFFIXES:
            yield path, relative.as_posix()


def file_hashes(root):
    root = Path(root).resolve()
    return {relative: sha256_file(path) for path, relative in package_files(root)}


def compute_package_hash(hashes):
    digest = hashlib.sha256()
    for relative, file_hash in sorted(hashes.items()):
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(file_hash.encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()


def validate_component_paths(root, manifest):
    root = Path(root).resolve()
    for field in ("commands", "skills", "agents"):
        value = manifest.get(field)
        if value is None:
            continue
        entries = value if isinstance(value, list) else [value]
        for entry in entries:
            if not isinstance(entry, str) or not entry.startswith("./"):
                raise ValueError(f"Manifest {field} paths must start with ./")
            resolved = (root / entry).resolve()
            if not resolved.is_relative_to(root):
                raise ValueError(f"Manifest {field} path escapes plugin root: {entry}")
            if not resolved.exists():
                raise ValueError(f"Manifest {field} path does not exist: {entry}")


def load_manifest(root):
    root = Path(root).resolve()
    manifest_path = root / "kimi.plugin.json"
    with manifest_path.open("r", encoding="utf-8") as handle:
        manifest = json.load(handle)
    if not isinstance(manifest, dict):
        raise ValueError("Plugin manifest must be a JSON object")
    for field in ("name", "version", "description"):
        if not isinstance(manifest.get(field), str) or not manifest[field].strip():
            raise ValueError(f"Plugin manifest requires a non-empty {field}")
    if not NAME_PATTERN.fullmatch(manifest["name"]):
        raise ValueError(f"Invalid plugin id: {manifest['name']}")
    validate_component_paths(root, manifest)
    return manifest


def describe_plugin(root):
    root = Path(root).resolve()
    manifest = load_manifest(root)
    hashes = file_hashes(root)
    return {
        "status": "ok",
        "name": manifest["name"],
        "version": manifest["version"],
        "package_hash": compute_package_hash(hashes),
        "file_count": len(hashes),
        "commands": manifest.get("commands"),
        "skills": manifest.get("skills"),
        "agents": manifest.get("agents"),
    }
