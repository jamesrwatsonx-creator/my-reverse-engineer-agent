#!/usr/bin/env python3
"""Run wakaru bundle decompilation on an owned sample."""
from adapter_runtime import main, node_command


def command(spec, args, run_dir):
    return node_command(spec, args.node_modules, run_dir, "wakaru")


if __name__ == "__main__":
    raise SystemExit(main("wakaru", command, node=True))