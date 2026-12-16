# Blockliner: block_order.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The order blocks appear in inside a palette category: simple first (Print, Variable, Input ...), involved last.
`languages/block_order.json` lists block ids once for every language; ids it doesn't know follow, by name. Pure module."""

import json
import os


def rank_of(languages_path):
    """{block id: position}. Empty when the file is missing or unreadable (the palette then goes by name)."""
    try:
        with open(os.path.join(languages_path, "block_order.json"), encoding="utf-8") as f:
            ids = json.load(f).get("order", [])
    except (OSError, ValueError, AttributeError):
        return {}
    return {bid: i for i, bid in enumerate(ids) if isinstance(bid, str)}
