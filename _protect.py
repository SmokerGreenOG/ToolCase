#!/usr/bin/env python3
"""
_protect.py — Central attribution constant for ToolCase.

Exports MAKER = "SmokerGreenOG" for ToolCase modules to reference.

ToolCase is released under the MIT License (see LICENSE):
Copyright (c) 2026 SmokerGreenOG & Sabine.

This module contains attribution metadata only. It intentionally performs no
integrity check and never blocks execution: the MIT License allows anyone to
use, copy, modify, merge, publish, distribute, sublicense and/or sell copies
of the software, provided the copyright and permission notice in LICENSE is
included in all copies or substantial portions of the software.

Keeping this constant and the __maker__ declarations credits the original
authors, but MIT does not require them to be kept in modified source files.
"""

from toolcase_core.console import configure_console

configure_console()

__all__ = ["MAKER"]
MAKER = "SmokerGreenOG"
