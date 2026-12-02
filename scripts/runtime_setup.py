"""Repository-local setup and diagnostic entry point. No global upgrades."""
import argparse
import importlib.metadata
import json
from pathlib import Path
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
    import os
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
