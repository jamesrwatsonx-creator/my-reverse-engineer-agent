"""Repository-local setup and diagnostic entry point. No global upgrades."""
import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import venv

ROOT=Path(__file__).resolve().parents[1]
ENV=ROOT/".runtime-venv"

def interpreter():
    return ENV/("Scripts/python.exe" if sys.platform=="win32" else "bin/python")

def setup():
    venv.EnvBuilder(with_pip=True).create(ENV)
    subprocess.run([str(interpreter()),"-m","pip","install","-r",str(ROOT/"requirements-runtime.txt"),
                    "-r",str(ROOT/"requirements-native.txt")],check=True)
    print("Local dependencies installed. Run doctor with the virtual environment interpreter.")

def satisfies(version, spec):
    """Minimal npm engines check for '^X.Y.Z' and '>=X.Y.Z' alternatives (the forms REA uses)."""
    v=tuple(int(x) for x in re.findall(r"\d+",version)[:3])
    for alt in spec.split("||"):
        m=re.fullmatch(r"\s*(\^|>=)(\d+)\.(\d+)\.(\d+)\s*",alt)
        if not m:
            return None  # unsupported range syntax: report unknown, never a false pass
        low=tuple(int(x) for x in m.groups()[1:])
        if v>=low and (m.group(1)==">=" or v[0]==low[0]):
            return True
    return False

def rea_qualification(results):
    """Compare installed REA with the catalog pin, its own Node engines and Ghidra health."""
    from agent_worker import executable,invoke
    from rea_evidence import qualified_version
    out={}
    pin=qualified_version()
    installed=(results.get("rea",{}).get("version") or [None])[0]
    out["rea_qualification"]={"pin":pin,"installed":installed,"status":"QUALIFIED_VERSION" if installed==pin else "REQUALIFY"}
    try:
        root=invoke([executable("npm"),"root","-g"],timeout=20).stdout.strip()
        engines=json.loads((Path(root)/"rea-agents"/"package.json").read_text(encoding="utf-8")).get("engines",{}).get("node")
        node=results.get("node",{}).get("version",[""])[0]
        ok=satisfies(node,engines) if engines else None
        out["rea_node_engine"]={"required":engines,"node":node,"status":{True:"SUPPORTED",False:"UNSUPPORTED",None:"UNKNOWN"}[ok]}
    except (RuntimeError,OSError,ValueError,subprocess.TimeoutExpired) as e:
        out["rea_node_engine"]={"status":"BLOCKED","reason":type(e).__name__}
    try:
        p=invoke([executable("rea"),"doctor","--provider","ghidra","--json"],timeout=120)
        checks=[c for c in json.loads(p.stdout).get("checks",[]) if str(c.get("name","")).startswith("ghidra")]
        bad=[c["name"] for c in checks if c.get("classification")!="healthy"]
        out["ghidra"]={"status":"HEALTHY" if checks and not bad else "UNHEALTHY","failing_checks":bad,"source":"rea doctor --provider ghidra --json"}
    except (RuntimeError,OSError,ValueError,subprocess.TimeoutExpired) as e:
        out["ghidra"]={"status":"BLOCKED","reason":type(e).__name__}
    home=os.environ.get("GHIDRA_INSTALL_DIR")
    props=Path(home)/"Ghidra"/"application.properties" if home else None
    if props and props.is_file():
        kv=dict(l.split("=",1) for l in props.read_text(encoding="utf-8").splitlines() if "=" in l and not l.startswith("#"))
        out["ghidra"].update(version=kv.get("application.version"),java_min=kv.get("application.java.min"))
    try:
        p=invoke([executable("java"),"-version"],timeout=20)
        m=re.search(r'version "([^"]+)"',p.stderr+p.stdout)
        out["java"]={"version":m.group(1) if m else None}
        if m and out["ghidra"].get("java_min"):
            out["java"]["meets_ghidra_min"]=int(re.match(r"\d+",m.group(1)).group())>=int(out["ghidra"]["java_min"])
    except (RuntimeError,OSError,subprocess.TimeoutExpired) as e:
        out["java"]={"status":"BLOCKED","reason":type(e).__name__}
    return out

def doctor():
    from agent_worker import executable,invoke
    results={}
    for name,args in {"node":["--version"],"npm":["--version"],"gh":["--version"],
                      "codex":["--version"],"claude":["--version"],"rea":["--version"]}.items():
        try:
            p=invoke([executable(name),*args],timeout=20)
            results[name]={"status":"AVAILABLE" if p.returncode==0 else "FAIL",
                           "version":p.stdout.strip().splitlines()[:1]}
        except (RuntimeError,OSError,subprocess.TimeoutExpired) as e:
            results[name]={"status":"BLOCKED","reason":type(e).__name__}
    for package in ("lief","jsonschema"):
        try:
            results[package]={"status":"INSTALLED","version":importlib.metadata.version(package)}
        except importlib.metadata.PackageNotFoundError:
            results[package]={"status":"MISSING"}
    results.update(rea_qualification(results))
    results["jev"]={"status":"KEY_PRESENT" if os.environ.get("TYPESAFE_API_KEY") else "KEY_MISSING", "note":"No network request made"}
    results["python"]={"version":sys.version.split()[0],"status":"AVAILABLE"}
    results["note"]="Availability only; not authentication, MCP connectivity or live research qualification."
    return results

def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["setup","doctor","probe"])
    p.add_argument("--provider",choices=["codex","claude"])
    args=p.parse_args()
    if args.action=="setup":
        setup()
    elif args.action=="doctor":
        print(json.dumps(doctor(),indent=2))
    else:
        if not args.provider:
            p.error("--provider required for probe")
        from agent_worker import run
        from concurrent_intelligence import GUIDANCE
        result=run(args.provider,{"instructions":GUIDANCE,
            "question":"Return one HYPOTHESIS finding about an owned fictional notes app, no external research, no followups.",
            "decision":"Worker contract qualification","target":"fictional fixture","allow_web_search":False})
        if not result["findings"]:
            raise RuntimeError("Probe returned no finding")
        print(json.dumps({"status":"LIVE_RESPONSE_REVIEW_REQUIRED","result":result},indent=2))

if __name__=="__main__":
    main()
