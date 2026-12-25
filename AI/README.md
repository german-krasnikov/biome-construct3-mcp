# Maintainer Notes

This repository is an MCP server and CLI that reads a Construct 3 folder project, finds placed instances and changes one world `x` or `y` at a time.
A write must name the value the caller last read.
A pinned third-party [Construct 3 MCP server](https://github.com/liauw-media/construct3-mcp) does every write and most reads over private stdio; nothing here talks to an open editor.

## Index

| File | For |
|---|---|
| [architecture.md](architecture.md) | processes, request path, modules, invariants, failures, extension points, tests |
| [Tool catalog](../docs/tools.md) | the ten tools (generated). `c3biome describe <tool>` adds types and defaults |
| [Recorded run](../docs/recorded-run.md) | terminal commands and replies behind the README pictures |
| [Live playtest](../tests/live/README.md) | opt-in macOS test against the real editor |
| [Root README](../README.md) | user setup and limits |

## Where Things Live

| Path | Holds |
|---|---|
| `server/src/construct3_mcp/` | the Python package; hand-written except `generated/` |
| `server/src/construct3_mcp/assets/demo-runtime.js` | main script of the demo project |
| `server/src/construct3_mcp/batch-guide.md` | skill text shipped to MCP clients; runtime asset, loaded by `skills.py` |
| `server/tests/test_construct.py` | the test suite |
| `dsl/` | declarations and `generate.py` |
| `tests/live/` | `preview.mjs` and its `preview.core-data` |
| `docs/` | generated tool catalog, recorded run, images |
| `.github/workflows/verify.yml` | the CI job (Linux) |

## Which File Owns Which Fact

| Fact | Owner | Copies and checks |
|---|---|---|
| Tool names, arguments, defaults, effects, descriptions | `dsl/scene-tools.biome` | `generated/tools.py`, `docs/tools.md`; `batch-guide.md` names some of them by hand, `test_construct.py` all of them |
| Expected catalog shape, stated independently | `dsl/scene-expectations.core-data` | compared by `dsl/generate.py:main` |
| Allowed public tool names | `dsl/public-names.core-data` in [biome-game-engine-core-mcp](https://github.com/german-krasnikov/biome-game-engine-core-mcp) (`construct3: true` on an `OP`) | generated there into `src/biome_editor/public_names.json`; `dsl/generate.py:main` compares against it |
| Writable fields, row maximum, label length, upstream revision | `dsl/adapter.core-data` | `generated/policy.py`; CI reads the upstream revision from that file |
| Demo objects and positions | `dsl/demo.core-data` | `generated/demo.py`; repeated by hand in `test_construct.py`, `demo-runtime.js`, `preview.core-data` |
| Core package pin `46ab6e3a66010e4f02a744a10ffd4ab8a9766300` | `server/pyproject.toml` and `dsl/biome.project` | `server/uv.lock`; CI requires the two to match |
| Compiler pin | `TOOLCHAIN` line of `dsl/biome.project` | checked by the core's generator |
| `biome-mcp` pin (CLI and compact profile) | `pyproject.toml` of the core | `server/uv.lock` |
| Command names, Python floor, package version | `server/pyproject.toml` | |

The upstream revision `1eb4973e0d032fba794c719b1e3971cf71e188a3` is also written by hand in the root README (setup commands and license link), in `docs/recorded-run.md` and below. Change all of them together.

The root README, `docs/recorded-run.md`, `docs/assets/film.svg` and `docs/assets/how-it-works.svg` also repeat demo values and replies. No generator for the SVG files is in this repository; edit them by hand. A new upstream revision can change the "83 tools" count in the root README, and a new package version changes "0.1.0" there. A new tool changes the tool counts there and in this folder.

After changing the version or a Python package pin, run `uv lock --project server`. Moving the core pin also edits `dsl/biome.project`, so it needs the compiler to refresh the content lock.

## Generated Files, Do Not Edit

- `server/src/construct3_mcp/generated/demo.py`, `policy.py`, `tools.py` (`__init__.py` beside them is an ordinary empty file)
- `docs/tools.md`
- `dsl/content-lock.json`
- `dsl/project.lock` belongs to the compiler

`dsl/content-lock.json` holds digests of the generated files and of their sources, `dsl/generate.py` included. CI fails on any mismatch. Regeneration needs the `biome-dsl` compiler, which is not public: without it you cannot change `dsl/` or the generated files.

## Setup

You need macOS or Linux, Python 3.11+, uv, Git, and Node.js with npm. CI uses Python 3.12, uv 0.12.1 and Node.js 24.1.0; the pinned upstream declares Node.js 18 or newer. Run from the repository root. Skip the clone if you already did the README quick start.

```sh
upstream="$HOME/.local/share/biome-mcp/construct3-upstream"
git clone https://github.com/liauw-media/construct3-mcp.git "$upstream"
git -C "$upstream" checkout 1eb4973e0d032fba794c719b1e3971cf71e188a3
npm --prefix "$upstream" ci
uv sync --project server --locked
```

`npm ci` also builds `dist/`. For a checkout elsewhere, set `BIOME_CONSTRUCT3_UPSTREAM`. `uv sync` puts the commands in `server/.venv/bin`; run one with `uv run --project server --locked c3biome list`.

## Tests and Gates

CI runs these two after installing the upstream:

```sh
uv run --project server --locked ruff check dsl server/src server/tests
uv run --project server --locked pytest -c server/pyproject.toml -q server/tests -n 3 --dist load
```

Expect `All checks passed!` and `35 passed`. `-n 3` runs three test processes (`pytest-xdist`). The two `live` tests start the real upstream, so they are much slower than the rest. They do not open Construct. Without the upstream:

```sh
uv run --project server --locked pytest -c server/pyproject.toml -q -m "not live" server/tests
```

Expect `33 passed, 2 deselected`.

CI also checks the digests and the core pin: the step `Verify the DSL content lock and dependency pin` in `verify.yml`. Run its script from the repository root with Python 3.11+:

```sh
awk '/shell: python/{f=1;getline;next} /- name: Install the pinned/{f=0} f' .github/workflows/verify.yml | sed 's/^          //' | python3
```

It prints nothing when everything matches.

The editor playtest is manual: `node tests/live/preview.mjs`, macOS only. Its [guide](../tests/live/README.md) expects the environment in `server/.venv/bin`, so run `uv sync --project server --locked` first or set `BIOME_CONSTRUCT3_BIN`. It also needs the `biome-dsl` compiler.

### With compiler access

Put `biome-dsl` and `biome-game-engine-core-mcp` next to this repository, each at its pin in `dsl/biome.project`. A newer `biome-dsl` checkout is accepted while its tool files equal the pinned revision.

```sh
python3 dsl/generate.py --check
python3 dsl/generate.py
```

The first reports stale outputs, the second rewrites them. `BIOME_DSL_ROOT` moves the compiler; the core must be the sibling folder. `BIOME_NODE` selects the Node.js binary.

## Environment Variables

| Variable | Meaning |
|---|---|
| `BIOME_CONSTRUCT3_PROJECT` | a `.c3proj` file, or a folder with exactly one; default is the current folder |
| `BIOME_CONSTRUCT3_UPSTREAM` | upstream checkout; default `~/.local/share/biome-mcp/construct3-upstream` |
| `BIOME_CONSTRUCT3_TEST_ARCHIVE` | tests: check this `.c3p` instead of a fresh demo |
| `BIOME_CONSTRUCT3_BIN` | live playtest: folder with the installed commands |
| `BIOME_CONSTRUCT3_REPLAY_X` | live playtest: repeat a run with this coordinate |
| `BIOME_DSL_ROOT` | compiler checkout, for generation and the live playtest |
| `BIOME_NODE` | Node.js binary, for generation and the live playtest |

## Known Limits

Product:

- Ten tools, nine of them read-only. The one write tool changes `x` or `y` of a placed instance, one value per call. No new objects, event edits, Preview, play or export.
- **Tags are split at commas only** (`bridge.py:ConstructBridge.find`), but the Construct editor separates them with spaces, for example `"tags": "instructions keyboard"` in Scirra's public `airborne-explorer` example. `keyboard` finds nothing there; `*keyboard*` does. A wildcard also matches longer words that contain the text. The demo has one tag per instance, so no test covers this.
- Family names do not match; `find_nodes` compares object type and tags.
- `get_project` names at most the first 10 object types, layouts and event sheets, because the upstream cuts these lists. `statistics` in the same reply holds the full counts. The other names are the file names in `objectTypes/`, `layouts/` and `eventSheets/`, and the tools accept them.
- `get_project` lists families and font, sound and music files only from the top level of their folders. `get_family` does not find a family in a subfolder. `statistics.families` counts all of them.
- Upstream errors and the `note` in the `get_project` reply suggest list tools such as `list_layouts`, which callers cannot call.
- Pass a layout name exactly as the file in `layouts/` is named; other casing worked on macOS and is not tested on a case-sensitive disk.
- `get_scene_tree` leaves out layers below `depth` (default 3, maximum 5) without a notice. `format: text` does not mention non-world instances; `json` gives their count.
- `get_node_components` returns what the object type itself declares: variable names and types, not values. `get_layout` holds the values, `get_family` what a family adds.
- `get_object_type` looks for `.png` files only (`bridge.py:_resolve_frame_image`, `_resolve_single_image`). Construct stores a JPEG image as `.jpg`, so the whole call fails, or the reply names a leftover PNG of the same name. The call also fails if one image file is missing.
- Text replies over 16,000 bytes are cut in the CLI and in the `compact` profile (`agent_surface.py` of the `biome-mcp` package). The first line says `output clipped`. `--json`, `output: "json"` and `--profile full` return everything.
- The lock works between Biome processes only. An open editor or another program can still overwrite the file.
- Each write that changes a value leaves the previous layout in `<layout>.json.bak`, one step deep. The adapter does not return its path or restore it.
- A write changes one instance record. Children attached to it in the hierarchy keep their stored coordinates; how the editor shows that is not verified.
- Writes need POSIX (`fcntl`). Reads on Windows are untested.
- `RW_IDEM` does not mean "retry freely": repeating a successful call returns a stale error and leaves the file as it is.
- Upstream start-up lines go to stderr on each operation. Errors can contain absolute paths.

Tooling:

- `c3biome --help` lists `tree`, a command of the shared CLI. Here it always fails with `Missing required keyword only argument`: `get_scene_tree` needs `layout`, and `tree` has no option for it. Use `c3biome call get_scene_tree '{"layout":"Start"}'`.
- `construct3-biome-demo pack` is for the demo. It needs the project file to be named `project.c3proj`. It packs `project.c3proj`, `eventSheets`, `layouts`, `objectTypes`, `icons`, `images` and `scripts` (`demo.py:pack`) and would drop families, sounds, fonts, timelines and other folders of a larger project.
- `construct3-biome-demo create` without an upstream checkout fails with `No such file or directory: …/test/fixtures/c3-loadable-minimal`, not with the install hint.
- The upstream check compares Git `HEAD` only. Local edits or an old `dist/` pass.
