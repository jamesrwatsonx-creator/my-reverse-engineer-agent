#!/usr/bin/env python3
"""Check satisfiable and contradictory owned SMT constraints."""
from adapter_runtime import main, python_command


def command(spec, args, run_dir):
    return python_command(spec, run_dir)


if __name__ == "__main__":
    raise SystemExit(main("z3", command))
