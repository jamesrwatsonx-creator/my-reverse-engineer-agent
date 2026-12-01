import importlib.metadata, json, subprocess, sys
try:
    dist = importlib.metadata.distribution('mitmproxy')
    version = dist.version
    proc = subprocess.run([sys.executable, '-m', 'mitmproxy', '--version'], capture_output=True, text=True, timeout=30)
    out = {'tool': 'mitmproxy', 'version': version, 'cli_exit': proc.returncode, 'cli_output_nonempty': bool(proc.stdout.strip() or proc.stderr.strip())}
    sys.stdout.write(json.dumps(out))
except Exception as exc:
    sys.stderr.write(str(exc)); sys.exit(1)