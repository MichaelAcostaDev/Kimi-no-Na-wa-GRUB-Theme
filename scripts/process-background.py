#!/usr/bin/env python3
"""Compatibility entry point for the Shell-based image processor."""

from __future__ import annotations

import os
import sys
from pathlib import Path

processor = Path(__file__).with_name("process-background.sh")
os.execvp("bash", ["bash", str(processor), *sys.argv[1:]])
