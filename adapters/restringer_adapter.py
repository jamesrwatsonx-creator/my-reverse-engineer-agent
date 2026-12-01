#!/usr/bin/env python3
"""Run restringer string reconstruction on an owned sample."""
from adapter_runtime import main, node_command


def command(spec, args, run_dir):
    return node_command(spec, args.node_modules, run_dir, "restringer")


if __name__ == "__main__":
    raise SystemExit(main("restringer", command, node=True))