import argparse
import json
import os
import shutil
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = REPOSITORY_ROOT / "firm" / "redteam-dd"


def runtime_api(source):
    source = Path(source).resolve()
    sys.path.insert(0, str(source))
    try:
        from runtime.package import compute_package_hash, describe_plugin, file_hashes

        return describe_plugin, file_hashes, compute_package_hash
    finally:
        sys.path.pop(0)


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def atomic_write_json(path, value):
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except Exception:
        Path(temporary).unlink(missing_ok=True)
        raise


def load_registry(home):
    registry_path = Path(home).resolve() / "plugins" / "installed.json"
    if not registry_path.exists():
        return registry_path, {"version": 1, "plugins": []}
    with registry_path.open("r", encoding="utf-8") as handle:
        registry = json.load(handle)
    if not isinstance(registry, dict) or not isinstance(registry.get("plugins"), list):
        raise ValueError(f"Invalid plugin registry: {registry_path}")
    return registry_path, registry


def update_registry(home, source, destination, manifest):
    registry_path, registry = load_registry(home)
    now = utc_now()
    plugin_id = manifest["name"]
    entries = [entry for entry in registry["plugins"] if entry.get("id") == plugin_id]
    previous = entries[0] if entries else {}
    entry = {
        **previous,
        "id": plugin_id,
        "root": str(destination.resolve()),
        "source": "local-path",
        "enabled": True,
        "installedAt": previous.get("installedAt", now),
        "updatedAt": now,
        "originalSource": str(source.resolve()),
    }
    registry["plugins"] = [
        existing for existing in registry["plugins"] if existing.get("id") != plugin_id
    ]
    registry["plugins"].append(entry)
    atomic_write_json(registry_path, registry)
    return registry_path


def install_plugin(source, home):
    source = Path(source).resolve()
    home = Path(home).resolve()
    describe_plugin, file_hashes, compute_package_hash = runtime_api(source)
    description = describe_plugin(source)
    source_hashes = file_hashes(source)
    managed = home / "plugins" / "managed"
    managed.mkdir(parents=True, exist_ok=True)
    destination = managed / description["name"]
    staging = Path(tempfile.mkdtemp(prefix=f".{description['name']}-staging-", dir=managed))
    backup = managed / f".{description['name']}-backup-{uuid.uuid4().hex}"
    try:
        shutil.copytree(
            source,
            staging,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns(
                ".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "*.pyc", "*.pyo"
            ),
        )
        staged_hashes = file_hashes(staging)
        if staged_hashes != source_hashes:
            raise RuntimeError("Staged plugin hash verification failed")
        if destination.exists():
            os.replace(destination, backup)
        try:
            os.replace(staging, destination)
        except Exception:
            if backup.exists():
                os.replace(backup, destination)
            raise
        try:
            registry_path = update_registry(home, source, destination, description)
        except Exception:
            shutil.rmtree(destination)
            if backup.exists():
                os.replace(backup, destination)
            raise
        if backup.exists():
            shutil.rmtree(backup)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return {
        "status": "installed",
        "name": description["name"],
        "version": description["version"],
        "package_hash": compute_package_hash(source_hashes),
        "file_count": len(source_hashes),
        "destination": str(destination),
        "registry": str(registry_path),
        "generated_at": utc_now(),
    }


def check_deployment(source, home):
    source = Path(source).resolve()
    home = Path(home).resolve()
    describe_plugin, file_hashes, compute_package_hash = runtime_api(source)
    description = describe_plugin(source)
    destination = home / "plugins" / "managed" / description["name"]
    registry_path = home / "plugins" / "installed.json"
    issues = []
    if not destination.is_dir():
        issues.append("Managed plugin directory is missing")
    else:
        try:
            if file_hashes(destination) != file_hashes(source):
                issues.append("Managed files differ from source files")
        except Exception as error:
            issues.append(f"Managed plugin validation failed: {error}")
    try:
        _, registry = load_registry(home)
        entries = [entry for entry in registry["plugins"] if entry.get("id") == description["name"]]
        if not entries:
            issues.append("Plugin registry entry is missing")
        else:
            entry = entries[0]
            if entry.get("enabled") is not True:
                issues.append("Plugin registry entry is not enabled")
            if entry.get("source") != "local-path":
                issues.append("Plugin registry source must be local-path")
            root = entry.get("root")
            if not isinstance(root, str) or Path(root).resolve() != destination.resolve():
                issues.append("Plugin registry root does not match managed directory")
    except Exception as error:
        issues.append(str(error))
    return {
        "status": "ok" if not issues else "mismatch",
        "name": description["name"],
        "version": description["version"],
        "package_hash": compute_package_hash(file_hashes(source)),
        "destination": str(destination),
        "registry": str(registry_path),
        "issues": issues,
        "generated_at": utc_now(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Install or verify the RedTeam DD managed plugin copy")
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--install", action="store_true")
    actions.add_argument("--check", action="store_true")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument(
        "--home",
        type=Path,
        default=Path(os.environ.get("KIMI_CODE_HOME", Path.home() / ".kimi-code")),
    )
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args(argv)
    try:
        result = install_plugin(arguments.source, arguments.home) if arguments.install else check_deployment(arguments.source, arguments.home)
        exit_code = 0 if result["status"] in {"installed", "ok"} else 1
    except Exception as error:
        result = {"status": "error", "error": str(error), "generated_at": utc_now()}
        exit_code = 1
    if arguments.output:
        atomic_write_json(arguments.output, result)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
