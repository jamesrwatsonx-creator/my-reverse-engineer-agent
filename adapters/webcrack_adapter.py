#!/usr/bin/env python3
"""Run webcrack deobfuscation on an owned obfuscated sample."""
from adapter_runtime import main, node_command


def command(spec, args, run_dir):
    return node_command(spec, args.node_modules, run_dir, "webcrack")


if __name__ == "__main__":
    raise SystemExit(main("webcrack", command, node=True))