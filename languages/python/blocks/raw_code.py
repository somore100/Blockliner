# Blockliner: languages/python/blocks/raw_code.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
block_id = "raw_code"
display_name = "Custom Code"
category = "Advanced"

params = [{"name": "code_line", "type": "code", "default": ""}]


def default_params():
    return {"code_line": ""}


def generate_code(params, children, lang="python"):
    """Escape hatch: outputs the given line of python code as-is."""
    return params.get("code_line", "") + "\n"


block_ui_description = {
    "label": "Custom Code",
    "params": params,
    "category": "Advanced",
    "description": "Write custom python code directly (advanced users only).",
}
