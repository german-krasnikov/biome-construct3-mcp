# Biome MCP for Construct 3

Find placed instances and edit their X or Y coordinate in a local Construct 3 folder project. The Python adapter uses the shared Biome MCP profiles and calls the pinned Construct 3 upstream privately over stdio. It does not open or edit an existing editor session.

## Install

Prerequisites are Python 3.11+, uv, Git, and Node.js. The write lock is supported on macOS and Linux. Install the CLI and build the pinned upstream.

```sh
uv tool install --editable ./server
upstream="$HOME/.local/share/biome-mcp/construct3-upstream"
mkdir -p "$(dirname "$upstream")"
git clone https://github.com/liauw-media/construct3-mcp.git "$upstream"
git -C "$upstream" checkout 1eb4973e0d032fba794c719b1e3971cf71e188a3
npm --prefix "$upstream" ci
```

The demo generator starts from Liauw Media’s MIT-licensed Construct 3 fixture. The seed and its assets are copied only into the local demo. Keep the [upstream MIT notice](https://github.com/liauw-media/construct3-mcp/blob/1eb4973e0d032fba794c719b1e3971cf71e188a3/LICENSE) with any redistributed copy of that material.

Set `BIOME_CONSTRUCT3_UPSTREAM` if the checkout lives elsewhere. `construct3-mcp` and `c3biome` are equivalent. `list`, `describe`, and `skills` work before the upstream or editor is available.

## Local demo

The generator creates an editable folder with two identical blue blocks, a gold token, and a score. The project is local and `test-project/` is ignored. Use a new folder for the demo and edit a disposable copy.

```sh
construct3-biome-demo create "$PWD/test-project"
construct3-biome-demo pack "$PWD/test-project" /tmp/biome-baseline.c3p
cp -R "$PWD/test-project" /tmp/biome-working-copy
export BIOME_CONSTRUCT3_PROJECT=/tmp/biome-working-copy/project.c3proj
c3biome doctor
c3biome list
c3biome describe set_node_property
c3biome call find_nodes '{"layout":"Start","pattern":"BiomeBlock"}' --json
c3biome call get_node_property '{"path":"Start/1","prop":"x"}' --json
c3biome call set_node_property '{"path":"Start/1","prop":"x","value":269,"expected_value":150}' --json
construct3-biome-demo pack /tmp/biome-working-copy /tmp/biome-edited.c3p
```

Use the address and coordinate returned by the reads when editing a different project. `find_nodes` matches a case-insensitive glob against object type or an individual tag, including instances in sub-layers. It returns up to 50 rows. A write requires the observed coordinate. The adapter rejects stale values and serializes Biome clients working on the same folder. It cannot lock a Construct editor or another process that writes to the files directly. Keep the working copy closed in the editor while editing it.

Open `/tmp/biome-edited.c3p` in the [official Construct 3 editor](https://editor.construct.net/) and run Preview. The archive is an editor project, not a game export. Click the preview to focus it, then press Space twice. The score should turn to 1 after the first press and stay there. For an independent runtime check, run this in the preview's developer console after the first render, and then again after the input.

```js
{
  const s = globalThis.__biomeConstructDemo();
  console.assert(s.layout === "Start" && s.target.x === 269 && s.reference.x === 480, s);
  console.log(s);
}
```

The baseline project should fail the coordinate assertion because its target is still at 150. Confirm `score: 0, tokenPresent: true` before input and `score: 1, tokenPresent: false` after input. Opening an archive and running preview are manual in this adapter. No play, export, or browser-control tool is exposed by Biome.

## MCP connection

Configure a stdio client with `construct3-mcp serve --profile compact` and set `BIOME_CONSTRUCT3_PROJECT` in its environment. In compact mode discover and invoke scene commands through the shared dispatcher. Use `--profile full` to call all three scene tools directly. See the [generated tool catalog](docs/tools.md).

## Develop and verify

Place the pinned checkouts of `biome-dsl` and `biome-game-engine-core-mcp` next to this repository. Their revisions are recorded in [the compiler manifest](dsl/biome.project). A newer `biome-dsl` checkout is accepted while its tool files equal the pinned revision. Runtime installation needs neither checkout.

```sh
python3 dsl/generate.py --check
uv run --project server --locked ruff check dsl server/src server/tests
uv run --project server --locked pytest -c server/pyproject.toml -q server/tests -n 3 --dist load
```

On Linux, build the upstream as above and run the same locked lint and pytest commands as CI. The live tests generate isolated demos, exercise both Biome profiles over stdio against that upstream, and compare independent file and archive reads before and after the edit. CI checks the committed DSL input/output digests. Actual compiler regeneration still requires the pinned sibling checkouts. CI does not launch the PWA. Use the [opt-in macOS preview runner](tests/live/README.md) to verify the real editor. Run `pytest -m "not live"` if the upstream is not installed.

The `TOOL` surface owns names, argument signatures, routing and effects. The compiler and shared forward printer derive Python registration and CLI metadata. Independent examples check the catalog shape. DATA owns adapter limits and demo placements. Native code handles the Construct port, file locking, layout traversal, and browser/runtime bindings. These mechanisms have one consumer and stay native.
