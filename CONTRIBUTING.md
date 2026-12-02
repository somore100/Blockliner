# Contributing to Blockliner

Thanks for wanting to help. Blockliner is a beta, source-available project (PolyForm Shield 1.0.0, see [NOTICE.md](NOTICE.md)). Contributions are accepted under that same license; by submitting one you confirm you have the right to do so.

## Report a bug

Open an [issue](https://github.com/somore100/Blockliner/issues/new/choose) with the bug template. Include your operating system, the Blockliner version (Help > About), the language you were generating, and the steps to reproduce. Log files are in `<data folder>/logs/blockliner.log` (`~/.local/share/blockliner` on Linux, `%APPDATA%\Blockliner` on Windows).

## Request a feature

Use the feature request template. Say what you are trying to do, not only what you want added. The [roadmap](README.md#roadmap) and [docs/backlog.md](docs/backlog.md) list what is already planned.

## Run it and the tests

```bash
git clone https://github.com/somore100/Blockliner.git
cd Blockliner
./setup_venv.sh
venv/bin/python main.py
venv/bin/python tests/run_all.py --pure     # tests that need no window
xvfb-run -a venv/bin/python tests/run_all.py  # everything, on a headless Linux machine
git config core.hooksPath githooks          # run lint and tests before every push
```

Windows: create the venv with `python -m venv venv`, install `requirements.txt`, and run `venv\Scripts\python tests\run_all.py`.

## Send a pull request

- Keep one change per pull request, with a test when it changes behaviour (tests live in `tests/`, one file per area, each printing `[OK]`/`[FAIL]`).
- Code is checked with `ruff check .` and `ruff format --check .` (configuration in `ruff.toml`, version pinned in `.github/workflows/tests.yml`). The whole test suite must pass.
- The core (language packs, block engine, project files, line checks) has no Tk in it and is tested without a window. Keep it that way.
- Add a line under "Next" in [RELEASE_NOTES.md](RELEASE_NOTES.md) for anything a user would notice.

## Add or improve blocks and languages

Blocks and languages are JSON files, not code. See [docs/language-packs.md](docs/language-packs.md) for the format, and copy a small pack such as `languages/go/` to start a new language.

## Improve the documentation

Fix anything that is wrong or stale. Please check claims against the code: for example which languages can run is decided by the `run` recipe in each `languages/*/manifest.json`.

## Be kind

See the [Code of Conduct](CODE_OF_CONDUCT.md).
