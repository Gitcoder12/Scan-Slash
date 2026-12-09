#!/usr/bin/env python3
"""Backward-compatible root entry point for the ScanSlash CLI."""

from scanslash.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
