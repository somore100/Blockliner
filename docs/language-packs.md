# Language packs: how Blockliner knows a language

Every language Blockliner can generate is a folder under `languages/`. There is no per-language Python code for the blocks themselves: adding a block or a language means adding JSON files. This page describes what is in those files today. It was written from the files in `languages/python/` and the loader in `engine/loader.py`; if the two disagree, the code wins.

## Folder layout

```
languages/python/
  manifest.json       name, version, comment token, how to run the language
  blocks/*.json       one file per block (Python has 79)
  concepts.json       blocks that code can be turned back into (code to blocks)
  node_types.json     the kinds of node (function, start) and their header lines
  includes.json       import lines to add automatically (empty in Python for now)
  presets.json        named bundles of libraries offered in the UI
  libraries/*.json    the libraries a block can import (math, json, ...)
```

Packs are validated when they load (`engine/schema.py`). A broken pack is rejected with a warning; it must never crash the app.

## manifest.json

```json
{
  "name": "Python",
  "version": "1.0.0",
  "author": "Blockliner",
  "kind": "code",
  "comment_token": "#",
  "run": { "setting": "python_command", "install": "Install Python 3 ...", "steps": [ ... ] }
}
```

- `name` and `version` are required strings.
- `comment_token` is used for the marker comments that record which node a piece of code came from.
- `run` is optional. Each step lists `tools` to try in order (for example `g++` then `clang++`) and an `argv` made from `{tool}`, `{file}`, `{exe}`, `{dir}` and `{name}`. C, C++, Rust and Java have two steps (compile, then run); the others have one. HTML has no `run` block. When no tool is found the app shows the `install` text.

## A block

`languages/python/blocks/absolute.json`:

```json
{
  "display_name": "Absolute Value",
  "category": "Math",
  "description": "Drops the minus sign of a number.",
  "template": "[[variable]] = abs([[value]])\n",
  "params": [
    { "name": "variable", "type": "variable", "default": "result" },
    { "name": "value", "type": "expression", "default": "-5" }
  ]
}
```

- `template` is the code the block writes. `[[name]]` is replaced by the parameter of that name.
- `params[].type` values used by the shipped packs: `expression`, `variable`, `identifier`, `string`, `choice`, `boolean`, `number`, `code`. The type decides which editing control the slot gets.
- `category` is the palette heading.

## concepts.json (code to blocks)

`concepts.json` describes blocks that can be recognised in existing code. Each entry has a `template`, `params` and a `match` section (for example `"node_kind": "call"` with a `slot_map`). Matching is how editing the code panel, importing a file and the Python "smart slots" turn text back into blocks. Anything that does not match stays a Raw Code block.

## node_types.json

Lists node kinds with a `header_template` such as `def [[name]]([[params]]):` and whether the kind is an entry point.

## Adding a language

1. Copy a small existing pack (for example `languages/go/`) to `languages/<name>/`.
2. Edit `manifest.json`: name, version, comment token and the `run` recipe.
3. Write blocks as JSON files. Start with Print, variables, if, loops and functions.
4. Add `concepts.json` entries for any block you want code to turn back into.
5. Run the tests (`venv/bin/python tests/run_all.py --pure`). Pack validation and the block schema are covered there.

Known limits of the pack system: smart slots work for Python only; for C, C++, C# and Java, raw code blocks lose indentation; C, Go and Rust output may need a program skeleton to compile (a roadmap item).

## Custom blocks without files

Inside the app, the custom block builder lets you create a block for the current language without editing the pack folder.
