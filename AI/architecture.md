# Architecture

Paths without a folder are in `server/src/construct3_mcp/`.

## Processes

```text
MCP client  --stdio-->  construct3-mcp serve  --stdio-->  node <upstream>/dist/index.js <project.c3proj>  -->  project files
shell       ------->    c3biome call          --stdio-->  (the same)
```

- Every operation checks `git rev-parse HEAD` in the upstream checkout, then starts a new Node process and closes it afterwards (`upstream.py:connect`, `keep_alive=False`).
- No daemon, no network port, no state between calls. `ConstructBridge.disconnect` is empty.
- The CLI calls the registered tool inside its own process; there is no second Biome server.

## Entry Points

| Command | Goes to |
|---|---|
| `construct3-mcp`, `c3biome`, `python -m construct3_mcp` | `cli.py:main`, then `engine_cli` of the `biome-mcp` package: `serve`, `skills`, `doctor`, `list`, `describe`, `call`, `tree` |
| `construct3-biome-demo` | `demo.py:main`: `create <folder>`, `pack <folder> <archive>` |

No subcommand means `serve`. The default profile is `compact`, which shows `discover_tools`, `tool_help`, `read_game_tool` and `edit_game_tool`. `--profile full` shows the ten tools of the [catalog](../docs/tools.md).

`server.py:create_server` builds the server from `create_engine_server` (core package), `generated/tools.py:register_all` and `register_engine_surface`. The last one also publishes the resources `biome://catalog`, `biome://skills/construct3-scene`, `skill://construct3-scene/SKILL.md` and `skill://construct3-scene/_manifest`, and the prompts `batch_guide` and `namespace_guide`.

## Path of One Write

`set_node_property {path: "Start/1", prop: "x", value: 269, expected_value: 150}`

1. **Schema**: `generated/tools.py` gives strict types (the string `"5"` is rejected) and no NaN or infinity; `create_engine_server` rejects unknown arguments.
2. **Error mapping**, `runtime.py:invoke`: `ConstructError` and `OSError` become MCP `ToolError`.
3. **Arguments**, `bridge.py:ConstructBridge.write_property`: `address` splits `layout/UID` at the last `/`; `check_property` allows `x` and `y`; `coordinate` requires finite numbers.
4. **Project**, `bridge.py:project_file`.
5. **Lock**, `bridge.py:project_write_lock`: `flock` on the project **folder**, retried every 50 ms for 5 s.
6. **Upstream**, `upstream.py:upstream_command` and `connect`: check the revision, start Node; `check_schema` for `get_layout_details`.
7. **Compare.** Read the layout. If the stored value differs from `expected_value`, stop. The comparison is exact, with no tolerance.
8. **No-op.** If it already equals `value`, return `changed: false` without writing.
9. **Write.** `check_schema` for `update_instance`, call it, require `success: true`.
10. **Read back** and compare. Return `path`, `prop`, `value`, `previous`, `changed: true`.

Inside step 9 the upstream refuses a file that changed since it read it, copies it to `.json.bak`, replaces it atomically and verifies the result.

## Reads

Reads take no lock. Each public tool calls the bridge method named by `FUNC` in `dsl/scene-tools.biome`.

| Tool | `ConstructBridge` method | Source of the reply |
|---|---|---|
| `find_nodes`, `get_node_property` | `find`, `read_property` | upstream `get_layout_details` |
| `get_scene_tree` | `get_scene_tree` | the same, reduced by `bridge.py:build_layer_tree`; `render_text_tree` makes the text form |
| `get_node_components` | `get_node_components` | `get_layout_details`, then `get_object_details` for the type of the instance |
| `get_project` | `get_project_summary` | upstream `get_project_summary`, plus `savedWithRelease` from the `.c3proj`, family names from `families/` and file names from `fonts/`, `sounds/` and `music/` |
| `get_layout`, `get_event_sheet` | `get_layout_details`, `get_eventsheet_details` | the upstream reply, unchanged |
| `get_object_type` | `get_object_details` | upstream `get_object_details`, plus `imageFile` for each animation frame or the single image |
| `get_family` | `_get_family_impl` | `families/<name>.json`, read by the bridge |

`imageFile` is the name of the matching `.png` file in `images/`; JPEG files are never matched. `bridge.py:_build_image_index` matches names after Unicode NFC normalization and lowercasing.

`find` walks layers, `subLayers` and `nonworld-instances` (`bridge.py:instances`), skips records without an integer UID and a type, matches a case-folded glob against the type and each comma-separated tag, and cuts long strings at 200 characters. Non-world instances are listed with `layer: null`; they have no coordinates to read.

## Modules

| File | Owns |
|---|---|
| `bridge.py` | project lookup, write lock, addresses, layout traversal, image file lookup, one method per tool, `probe_status` for `doctor` |
| `upstream.py` | `ConstructError`, revision check, stdio client, `call`, `check_schema` |
| `runtime.py` | result and error mapping |
| `server.py`, `cli.py`, `__main__.py` | registration and entry |
| `skills.py` | loads `batch-guide.md` as the skill `construct3-scene` |
| `demo.py` | `generate` copies the upstream fixture `test/fixtures/c3-loadable-minimal`, adjusts it, adds objects through the upstream and writes `scripts/biome-demo.js` (their UIDs followed by `demo-runtime.js`); it builds in a temporary folder, then renames. `pack` zips the folders the demo needs |
| `generated/` | catalog, limits, demo records; see [who owns which fact](README.md#which-file-owns-which-fact) |

Upstream tools called: `list_layouts`, `get_layout_details`, `get_object_details`, `get_eventsheet_details`, `get_project_summary`, `update_instance` by the bridge; `create_object`, `replace_sprite_image`, `add_instance_to_layout` by the demo generator.

## Invariants

Keep these when you change the code.

- The public surface is `TOOL_SPECS`. Upstream tools are never passed through.
- No write without a matching `expected_value`, under the lock, confirmed by a read back.
- The upstream must be at the pinned revision before use. The schemas of the tools that the bridge calls are checked first; `list_layouts` and the demo generator's tools are not.
- One upstream process per operation. `get_family` needs none.
- The lock is advisory and covers Biome processes only.
- `address` does not sanitize layout names. The upstream rejects paths that leave the project (`Path traversal detected`).
- Names that the bridge turns into a path itself are checked first: family names in `_get_family_impl`, object type and animation names in `bridge.py:_guard_name`.

## Failure Behaviour

The CLI prints the message to stderr and exits with 1. MCP returns a tool error. `c3biome doctor` prints `{"state": "Down", "error": …}` and exits with 1.

| Message | Cause |
|---|---|
| `Set BIOME_CONSTRUCT3_PROJECT to an exact .c3proj file …` | folder with none or several project files |
| `Construct folder project file not found: …` | wrong path or not a `.c3proj` |
| `Install Node.js and build pinned Construct 3 MCP at …` | no `node` on PATH or no `dist/index.js` |
| `Cannot verify the upstream checkout at …` | not a Git checkout, or no Git |
| `Construct 3 MCP at … must be pinned to …` | other revision |
| `Incompatible upstream tool schema for …` | upstream arguments changed |
| `Construct 3 upstream request failed for …` | crash or timeout (15 s for start and for each request); the detail is cut at 350 characters |
| `<upstream tool>: …` | the upstream refused the call, for example an unknown layout or a path outside the project; cut at 350 characters |
| `Stale coordinate for …: expected …, found …` | the file holds another value |
| `Another Biome process is writing this project` | lock not free within 5 s |
| `Construct writes require a macOS/Linux POSIX directory lock` | no `fcntl` |
| `Expected the layout/UID address returned by find_nodes` | malformed `path` |
| `Unsupported property. Choose …` | not `x` or `y` |
| `Supply a layout and a short type or tag glob` | empty layout, or a string over 200 characters |
| `limit must be between 1 and …` | bad `limit`; default 20, maximum 50 |
| `Supply a layout name`, `Supply an object type name`, `Supply an event sheet name`, `Supply a family name` | empty name, or over 200 characters |
| `depth must be between 1 and 5`, `format must be 'text' or 'json'` | bad argument of `get_scene_tree` |
| `Family not found: …`, `Invalid family name: …`, `Cannot read family …` | no such file at the top level of `families/`, a path in the name, or invalid JSON |
| `Image not found for type …` | `get_object_type`: an image has no `.png` file in `images/`; JPEG images are stored as `.jpg` |
| `Path traversal rejected…` | an object type or animation name with a character that file names cannot hold |
| `Instance UID … has no object type` | `get_node_components` on a damaged record |
| `No instance with UID …`, `Duplicate UID …`, `Instance UID … has no finite world coordinate …` | the address does not fit the layout |
| `Choose a new demo folder, … already exists` | `create` into an existing folder |
| `Use a demo folder and a new .c3p path outside the folder` | `pack`: no `project.c3proj`, archive inside the folder, or not `.c3p` |
| `Upstream did not confirm the project write`, `Upstream write was not visible on readback for …` | **the file may already be changed**; read before you retry |

An upstream crash or timeout during a write can also leave a changed file.

## Extension Points

Each one needs the compiler; see [generated files](README.md#generated-files-do-not-edit).

- **Another numeric world field** (the upstream also accepts `width`, `height`, `angle`, `zElevation`): add it to `position_fields` in `dsl/adapter.core-data`, regenerate, update the "x or y" wording in `batch-guide.md` and the root README, add a test. The bridge checks are driven by that list. `angle` is in radians.
- **New tool:** declare it in `dsl/scene-tools.biome` (with `FORWARD`, `FUNC`, `LEVEL ALWAYS`) and `dsl/scene-expectations.core-data`; in the core, add an `OP` with `construct3: true` to `dsl/public-names.core-data`, regenerate and commit there; move the core pin (see [who owns which fact](README.md#which-file-owns-which-fact)); write the bridge method named by `FUNC`; regenerate; add the tool to the tool list in `test_construct.py`, to the counts in the root README and `AI/`, and to `batch-guide.md` if agents need a hint.
- **New upstream revision:** change `dsl/adapter.core-data`, regenerate, update the [hand-written copies](README.md#which-file-owns-which-fact), run the live tests. `demo.py` also depends on the upstream fixture and its three write tools.

## Tests

| Test in `server/tests/test_construct.py` | Covers |
|---|---|
| `test_native_address_and_nested_layout` | addresses, sub-layers, duplicate UID |
| `test_cli_offline` | `list`, `describe`, `skills`, `doctor` and bad input without a project |
| `test_build_layer_tree_*`, `test_render_text_tree_*`, `test_get_scene_tree_*` | the layer tree: depth, indentation, tags, bad arguments |
| `test_get_node_components_*`, `test_get_layout_*`, `test_get_object_type_*`, `test_get_event_sheet_*` | the reply of each tool, with a mocked upstream |
| `test_get_project_*`, `test_get_family_*` | release, asset files, family file, path traversal |
| `test_get_object_details_*` | `imageFile`: nested folders, letter case, missing files, path traversal |
| `test_editor_archive_declares_executable_main` (`live`) | the packed demo declares its main script, so Preview runs it |
| `test_demo_through_full_and_compact_stdio` (`live`) | both profiles against the real upstream, stale and no-op writes, independent file and archive reads |

The seven tools `get_scene_tree`, `get_node_components`, `get_project`, `get_layout`, `get_object_type`, `get_event_sheet` and `get_family` have no test against the real upstream. No test covers JPEG images, family names in `get_project`, `c3biome tree`, matching by tag (one tag or several), the lock timeout, parallel writers, an edit between calls by another program, the revision or schema refusals, or Windows.
