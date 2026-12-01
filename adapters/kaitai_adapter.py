#!/usr/bin/env python3
"""Compile and invoke a Kaitai parser on an owned four-byte sample."""
from adapter_runtime import main, node_command


def command(spec, args, run_dir):
    return node_command(spec, args.node_modules, run_dir, "kaitai-struct-compiler", "kaitai-struct", "yaml")


if __name__ == "__main__":
    raise SystemExit(main("kaitai", command, node=True))
