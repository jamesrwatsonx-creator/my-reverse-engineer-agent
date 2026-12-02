"""Run pinned providers on repository-owned smoke inputs and retain receipts."""
import argparse
import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from importlib.metadata import PackageNotFoundError, distribution

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from gap_engine import case_path, load_routes
from receipts import (
    ROOT, artifact_manifest, file_hash, manifest_hash, read_json, receipt_validator, utc_now,
    verify_receipt, write_json, write_lock,
)

RESIDUAL = "Tool smoke only. Target behavior and independent functional equivalence remain untested."


class Blocked(Exception):
    """A precondition prevented starting the provider."""

    def __init__(self, reason, license_decision="DEFERRED"):
        super().__init__(reason)
        self.license_decision = license_decision


def node_command(spec, node_modules, run_dir, *packages):
    node = shutil.which("node")
    if not node:
        raise Blocked("Node.js is missing")
    if not node_modules:
        raise Blocked("Set --node-modules to the reviewed local installation")
    dependencies = {}
    for name, pin in spec["packages"].items():
        path = node_modules.resolve() / name
        if not (path / "package.json").is_file():
            raise Blocked(f"Node package {name} is missing")
        metadata = read_json(path / "package.json")
        if metadata.get("version") != pin["version"] or metadata.get("license") != pin["license"]:
            raise Blocked(f"Version or license differs from reviewed pin for {name}")
        files = {
            file.relative_to(path).as_posix(): file_hash(file)
            for file in path.rglob("*") if file.is_file()
        }
        dependencies[name] = manifest_hash(files)
    fixture = run_dir / "inputs" / pathlib.Path(spec["fixture"]).name
    argv = [node, str(fixture), *(str(node_modules.resolve() / name) for name in packages)]
    return argv, dependencies


def python_command(spec, run_dir):
    dependencies = {}
    for name, pin in spec["packages"].items():
        try:
            installed = distribution(name)
        except PackageNotFoundError as exc:
            raise Blocked(f"Python package {name} is missing from the adapter interpreter") from exc
        license_id = installed.metadata.get("License-Expression") or installed.metadata.get("License")
        if installed.version != pin["version"] or license_id != pin["license"]:
            raise Blocked(f"Version or license differs from reviewed pin for {name}")
        if not installed.files:
            raise Blocked(f"Installed files cannot be identified for {name}")
        files = {
            relative.as_posix(): file_hash(installed.locate_file(relative))
            for relative in installed.files if ".." not in relative.parts and relative.suffix != ".pyc"
        }
        dependencies[name] = manifest_hash(files)
    fixture = run_dir / "inputs" / pathlib.Path(spec["fixture"]).name
    return [sys.executable, "-I", "-B", str(fixture)], dependencies


def get_gap(case, slug, gap_id):
    register = read_json(case / "GAP_REGISTER.json")
    if register.get("target_slug") != slug or register.get("assessment") != "ASSESSED":
        raise ValueError("An assessed register for the selected investigation is required")
    matches = [gap for gap in register["items"] if gap.get("id") == gap_id]
    if len(matches) != 1 or not isinstance(matches[0].get("attempts"), list):
        raise ValueError("Exactly one registered gap with an attempts list is required")
    return register, matches[0]


def run(tool_id, command, args, *, root=ROOT):
    receipt_validator()  # Fail before launch if receipts cannot be validated.
    spec = read_json(root / "registry/smoke_tools.json")[tool_id]
    primary = root / spec["fixture"]
    if args.fixture.resolve() != primary.resolve():
        raise ValueError(f"Expected repository-owned fixture {spec['fixture']}")
    case = case_path(root, args.slug)
    if case.is_symlink() or case.parent.is_symlink() or (case / "GAP_REGISTER.json").is_symlink():
        raise ValueError("Unsafe investigation path")
    _, gap = get_gap(case, args.slug, args.gap_id)
    receipts = case / "receipts"
    if receipts.is_symlink():
        raise ValueError("Unsafe receipts directory")
    receipts.mkdir(exist_ok=True)
    run_dir = pathlib.Path(tempfile.mkdtemp(prefix=f"{tool_id}-", dir=receipts))
    (run_dir / "inputs").mkdir()
    input_paths = [f"inputs/{name}" for name in spec["inputs"]]
    for name, relative in zip(spec["inputs"], input_paths):
        source = primary.parent / name
        if source.is_symlink():
            raise ValueError("Smoke input cannot be a symlink")
        shutil.copyfile(source, run_dir / relative)
    input_hash = manifest_hash(artifact_manifest(run_dir, input_paths))
    started_at = utc_now()
    version, tool_hash = "unknown", None
    license_decision, exit_code = "DEFERRED", None
    result, residual = "BLOCKED", RESIDUAL
    stdout, stderr = b"", b""
    output_paths = ["stdout.log", "stderr.log"]
    try:
        if not args.approval_ref or not args.approval_ref.strip():
            raise Blocked("An explicit approval reference for the owned fixture is required")
        if gap.get("limitation") == "restricted":
            raise Blocked("Restricted gap requires a separately scoped independent fixture lane")
        routes, _ = load_routes(root)
        if tool_id not in routes.get(gap.get("route_id"), {}).get("tools", []):
            raise Blocked("Provider is outside the registered gap route")
        argv, dependencies = command(spec, args, run_dir)
        version = spec["version"]
        tool_hash = "sha256:" + manifest_hash(dependencies)
        write_json(run_dir / "provider.json", dependencies)
        output_paths.append("provider.json")
        license_decision = "APPROVED"
        proc = subprocess.run(
            argv, cwd=run_dir, env={"PATH": os.defpath, "HOME": str(run_dir), "LC_ALL": "C.UTF-8",
                                   "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1",
                                   "OPENBLAS_NUM_THREADS": "1", "MPLCONFIGDIR": str(run_dir / ".matplotlib"),
                                   # Windows CSPRNG/Winsock initialization aborts without SYSTEMROOT.
                                   **({"SYSTEMROOT": os.environ.get("SYSTEMROOT", r"C:\Windows")} if os.name == "nt" else {})},
            stdin=subprocess.DEVNULL, capture_output=True, timeout=60,
        )
        exit_code, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
        result = "FAIL"
        if exit_code == 0:
            try:
                observed = json.loads(stdout)
            except (ValueError, UnicodeError):
                observed = None
            if observed == spec["expected"]:
                result = "PASS"
                output_paths.append("result.json")
                write_json(run_dir / "result.json", observed)
            else:
                # Exit code 0 alone is insufficient to pass the smoke oracle.
                residual = f"Provider output did not match the smoke oracle. {RESIDUAL}"
    except Blocked as exc:
        license_decision, residual = exc.license_decision, str(exc)
    except subprocess.TimeoutExpired as exc:
        result, exit_code = "FAIL", 124
        stdout, stderr = exc.stdout or b"", exc.stderr or b""
        residual = f"Provider timed out after 60 seconds. {RESIDUAL}"
    except OSError as exc:
        residual = f"Provider setup or launch failed ({type(exc).__name__}, errno {exc.errno})"
        if exit_code is not None:
            raise

    shutil.rmtree(run_dir / ".matplotlib", ignore_errors=True)
    for name, data in (("stdout", stdout), ("stderr", stderr)):
        (run_dir / f"{name}.log").write_bytes(data)
    hashes = artifact_manifest(run_dir, output_paths)
    host = re.sub(r"[^a-z0-9_:]", "_", f"{platform.system()}:{platform.machine()}".lower())
    receipt = {
        "schema_version": 2, "target_slug": args.slug, "gap_id": args.gap_id,
        "tool_id": tool_id, "tool_version": version, "tool_commit_or_hash": tool_hash,
        "host_fingerprint": host, "input_hash": input_hash, "fixture_id": spec["fixture_id"],
        "input_artifact_paths": input_paths, "output_artifact_paths": output_paths,
        "output_hashes": [hashes[p] for p in output_paths], "started_at": started_at,
        "finished_at": utc_now(), "exit_code": exit_code,
        "stdout_hash": hashes["stdout.log"], "stderr_hash": hashes["stderr.log"],
        "license_decision": license_decision,
        "license_ref": spec["license_ref"] if license_decision == "APPROVED" else None,
        "authorization_ref": args.approval_ref or None, "evidence_label": "BLOCKED" if result == "BLOCKED" else "OBSERVED",
        "residual_gap": residual, "purpose": "SMOKE", "result": result,
    }
    path = run_dir / "receipt.json"
    write_json(path, receipt)
    verify_receipt(path)
    attempt = {
        "result": result, "purpose": "SMOKE", "tool_id": tool_id, "tool_version": version,
        "receipt": path.relative_to(case).as_posix(), "receipt_sha256": file_hash(path),
        "finished_at": receipt["finished_at"], "residual": residual,
    }
    with write_lock(case):
        register, gap = get_gap(case, args.slug, args.gap_id)
        gap["attempts"].append(attempt)
        write_json(case / "GAP_REGISTER.json", register)
    return receipt, path


def main(tool_id, command, *, node=False):
    parser = argparse.ArgumentParser(description=f"Run the owned {tool_id} smoke fixture")
    parser.add_argument("--fixture", type=pathlib.Path, required=True)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--gap-id", required=True)
    parser.add_argument("--approval-ref", help="Non-sensitive approval reference for the local smoke run")
    if node:
        parser.add_argument("--node-modules", type=pathlib.Path)
    args = parser.parse_args()
    try:
        if args.approval_ref is not None and not args.approval_ref.strip():
            raise ValueError("Approval reference must not be blank")
        receipt, path = run(tool_id, command, args)
        print(json.dumps({"result": receipt["result"], "receipt": path.relative_to(ROOT).as_posix(),
                          "reason": receipt["residual_gap"]}))
        return {"PASS": 0, "FAIL": 1, "BLOCKED": 2}[receipt["result"]]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
