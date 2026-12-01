#!/usr/bin/env python3
"""Run playwright availability and Chromium launch check."""
from adapter_runtime import main, node_command


def command(spec, args, run_dir):
    return node_command(spec, args.node_modules, run_dir, "playwright")


if __name__ == "__main__":
    raise SystemExit(main("playwright", command, node=True))