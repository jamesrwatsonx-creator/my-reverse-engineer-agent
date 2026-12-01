"""Validate receipt structure, record identity and retained artifact hashes."""
import hashlib
import json
import os
import pathlib
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import cache

ROOT = pathlib.Path(__file__).resolve().parents[1]


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        checksum = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def read_json(path):
    def unique_pairs(pairs):
        data = {}
        for key, value in pairs:
            if key in data:
                raise ValueError(f"Duplicate JSON key: {key}")
            data[key] = value
        return data

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)


def confined_file(base, relative):
    if not isinstance(relative, str) or "\\" in relative or any(
        component in {"", ".", ".."} for component in relative.split("/")
    ):
        raise ValueError(f"Unsafe relative path: {relative!r}")
    path = base
    for component in relative.split("/"):
        path = path / component
        if path.is_symlink():
            raise ValueError(f"Symlink in evidence path: {relative!r}")
    if not path.is_file():
        raise ValueError(f"Missing artifact: {relative!r}")
    return path


def artifact_manifest(base, paths):
    return {name: file_hash(confined_file(base, name)) for name in sorted(paths)}


def manifest_hash(manifest):
    return digest(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode())


@cache
def receipt_validator():
    try:
        from jsonschema import Draft202012Validator, FormatChecker
    except ImportError as exc:
        raise ValueError("Receipt validation requires python -m pip install -r requirements-runtime.txt") from exc
    schema = read_json(ROOT / "registry/receipt_schema.json")
    return Draft202012Validator(schema, format_checker=FormatChecker())


def validate_schema(receipt):
    error = next(receipt_validator().iter_errors(receipt), None)
    if error:
        field = ".".join(str(part) for part in error.absolute_path) or "receipt"
        raise ValueError(f"Invalid receipt {field}: {error.message}")


def verify_receipt(path):
    receipt = read_json(path)
    validate_schema(receipt)
    if datetime.fromisoformat(receipt["finished_at"].replace("Z", "+00:00")) < datetime.fromisoformat(
        receipt["started_at"].replace("Z", "+00:00")
    ):
        raise ValueError("Receipt finished before it started")
    base = path.parent
    inputs = artifact_manifest(base, receipt["input_artifact_paths"])
    outputs = artifact_manifest(base, receipt["output_artifact_paths"])
    if inputs.keys() & outputs.keys():
        raise ValueError("Input and output artifacts overlap")
    if manifest_hash(inputs) != receipt["input_hash"]:
        raise ValueError("Receipt input hash mismatch")
    if [outputs[name] for name in receipt["output_artifact_paths"]] != receipt["output_hashes"]:
        raise ValueError("Receipt output hash mismatch")
    for name in ("stdout", "stderr"):
        if outputs.get(f"{name}.log") != receipt[f"{name}_hash"]:
            raise ValueError(f"Receipt {name} hash mismatch")
    if receipt["result"] == "PASS" and not outputs.keys() - {"stdout.log", "stderr.log"}:
        raise ValueError("PASS requires a retained result artifact")
    return receipt


def verify_attempt(case, attempt, slug, gap_id):
    path = confined_file(case, attempt.get("receipt"))
    if not attempt.get("receipt_sha256") or file_hash(path) != attempt["receipt_sha256"]:
        raise ValueError("Attempt receipt hash mismatch")
    receipt = verify_receipt(path)
    if (receipt["target_slug"], receipt["gap_id"], receipt["result"]) != (slug, gap_id, attempt["result"]):
        raise ValueError("Receipt does not match attempt target, gap and result")
    for key in ("tool_id", "purpose"):
        if key in attempt and receipt[key] != attempt[key]:
            raise ValueError(f"Receipt does not match attempt {key}")
    return receipt


def write_json(path, data):
    """Replace a complete JSON file atomically in its own directory."""
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temp_path = pathlib.Path(stream.name)
        try:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
            temp_path.replace(path)
        finally:
            temp_path.unlink(missing_ok=True)


@contextmanager
def write_lock(directory):
    """Serialize cooperating writers without a tracked lock file (POSIX)."""
    import fcntl

    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)
