#!/usr/bin/env python3
"""Discover a known process in a synthetic event log."""
from adapter_runtime import main, python_command


def command(spec, args, run_dir):
    return python_command(spec, run_dir)


if __name__ == "__main__":
    raise SystemExit(main("pm4py", command))
