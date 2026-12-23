import argparse
import json
import re
import subprocess
import zipfile
from pathlib import Path

MAX_FILE_BYTES = 50 * 1024 * 1024
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"(?i)\b(?:api[_-]?key|access[_-]?token|secret|password)\b\s*[:=]\s*[\"'][^\"']+[\"']"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
)
TEXT_SUFFIXES = {".py", ".md", ".json", ".jsonl", ".csv", ".txt", ".toml", ".yaml", ".yml", ".diff", ".gitignore", ".gitattributes"}


def git(root, *arguments):
    return subprocess.run(["git", *arguments], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout


def verify_repository(root):
    root = Path(root).resolve()
    status = git(root, "status", "--porcelain")
    if status.strip():
        raise RuntimeError("Git working tree is not clean; commit final changes before packaging")
    if git(root, "rev-parse", "--is-shallow-repository").strip() != "false":
        raise RuntimeError("Shallow repositories are not accepted")
    subprocess.run(["git", "fsck", "--full"], cwd=root, capture_output=True, check=True)
    return {
        "head": git(root, "rev-parse", "HEAD").strip(),
        "branch": git(root, "branch", "--show-current").strip(),
        "commit_count": int(git(root, "rev-list", "--all", "--count").strip()),
        "shallow": False,
    }


def secret_findings(path, root):
    relative = path.relative_to(root).as_posix()
    lower = relative.lower()
    if path.name == ".env" or path.suffix.lower() in {".pem", ".key"} or "credentials" in path.parts:
        return [f"FORBIDDEN_FILE:{relative}"]
    if path.stat().st_size > MAX_FILE_BYTES or path.suffix.lower() not in TEXT_SUFFIXES:
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            return [f"SECRET_PATTERN:{relative}"]
    return []


def submission_files(root):
    root = Path(root).resolve()
    tracked = [item for item in git(root, "ls-files", "-z").split("\0") if item]
    files = {root / item for item in tracked}
    files.update(path for path in (root / ".git").rglob("*") if path.is_file())
    problems = []
    for path in sorted(files, key=lambda item: item.relative_to(root).as_posix()):
        if not path.is_file():
            problems.append(f"MISSING:{path.relative_to(root)}")
            continue
        if path.is_symlink():
            problems.append(f"SYMLINK:{path.relative_to(root)}")
        if path.stat().st_size >= MAX_FILE_BYTES:
            problems.append(f"LARGE_FILE:{path.relative_to(root)}")
        problems.extend(secret_findings(path, root))
    if problems:
        raise RuntimeError("Submission validation failed: " + "; ".join(problems))
    return sorted(files, key=lambda item: item.relative_to(root).as_posix()), len(tracked)


def create_submission(root, student_id):
    root = Path(root).resolve()
    repository = verify_repository(root)
    files, tracked_count = submission_files(root)
    output = root.parent / f"{student_id}-aic.zip"
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            archive.write(path, path.relative_to(root).as_posix())
    with zipfile.ZipFile(output) as archive:
        bad = archive.testzip()
        names = set(archive.namelist())
        if bad:
            raise RuntimeError(f"Corrupt ZIP member: {bad}")
        required = {".git/HEAD", ".git/config", ".git/refs/heads/main", "README.md"}
        missing = required - names
        if missing:
            raise RuntimeError(f"ZIP is missing required files: {sorted(missing)}")
    return {
        "status": "ok",
        "student_id": student_id,
        "zip": str(output),
        "zip_sha256": __import__("hashlib").sha256(output.read_bytes()).hexdigest(),
        "zip_file_count": len(files),
        "tracked_file_count": tracked_count,
        "git_directory_included": True,
        "secret_scan_passed": True,
        **repository,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Package the complete local project and full .git history")
    parser.add_argument("student_id")
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args(argv)
    try:
        result = create_submission(arguments.project, arguments.student_id)
        if arguments.output:
            Path(arguments.output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as error:
        print(json.dumps({"status": "error", "error": str(error)}, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
