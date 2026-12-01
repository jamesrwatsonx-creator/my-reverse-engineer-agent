#!/usr/bin/env python3
"""Run deterministic fast-check shrinking and passing-property checks."""
from adapter_runtime import main, node_command


def command(spec, args, run_dir):
    return node_command(spec, args.node_modules, run_dir, "fast-check")


if __name__ == "__main__":
    raise SystemExit(main("fast-check", command, node=True))
