# Biome MCP for Construct 3

**Let your AI agent move Construct 3 instances. Moves from outdated coordinates are refused.**

Construct 3 MCP server and CLI for folder projects (`.c3proj`) · Claude Code and other local MCP clients · macOS and Linux · runs on your machine · free, MIT license

It reads layouts, objects and event sheets, finds placed instances and changes one X or Y at a time. It edits the project files, so close the project in Construct 3 first.

[![A Construct 3 layout above its file. A blue block was moved from x 150 to x 269, and one line of layouts/Start.json changed. A dashed outline marks 150, where the AI still expects it. A write that expects 150 is refused. A second, identical block stays at 480.](docs/assets/film.svg)](docs/recorded-run.md)

Illustration of commands recorded in a terminal. No AI client took part in the recording. [See the commands and replies](docs/recorded-run.md).

[Quick start](#quick-start) · [Connect your AI client](#connect-your-ai-client) · [Tools](docs/tools.md)

## Quick Start

You need macOS or Linux, [uv](https://docs.astral.sh/uv/getting-started/installation/), Git, and Node.js with npm (CI uses Node.js 24). Step 2 adds a second open-source server that writes the files. You do not need Construct 3 yet.

**1. Install Biome.**

```sh
uv tool install "git+https://github.com/german-krasnikov/biome-construct3-mcp.git#subdirectory=server"
```

If uv warns that its folder is not on your `PATH`, run `uv tool update-shell` and open a new terminal.

**2. Get the file writer.** Biome checks each move. [Liauw Media's Construct 3 MCP server](https://github.com/liauw-media/construct3-mcp) writes it, at one pinned version.

```sh
upstream="$HOME/.local/share/biome-mcp/construct3-upstream"
git clone https://github.com/liauw-media/construct3-mcp.git "$upstream"
git -C "$upstream" checkout 1eb4973e0d032fba794c719b1e3971cf71e188a3
npm --prefix "$upstream" ci
```

Git mentions a detached HEAD, and npm reports known vulnerabilities in that server's packages. Neither stops the setup. If `npm ci` ends with an error, run that line again before you go on.

**3. Create a demo project** in a new folder.

```sh
construct3-biome-demo create c3-demo
export BIOME_CONSTRUCT3_PROJECT="$PWD/c3-demo"
```

The first command prints the path to `project.c3proj`. This page leaves out the start-up and log lines around each reply.

**4. Find the two blocks, then move the left one.** They look the same, but each has its own address.

```sh
c3biome call find_nodes '{"layout":"Start","pattern":"BiomeBlock"}'
```

```text
nodes: path	type	layer	tags
Start/1	BiomeBlock	Layer 0	biome_target
Start/2	BiomeBlock	Layer 0	biome_reference
truncated: false
```

`Start/1` is the left block, at x 150. `expected_value` names that starting point:

```sh
c3biome call set_node_property '{
  "path": "Start/1", "prop": "x",
  "value": 269, "expected_value": 150
}'
```

```text
path: Start/1
prop: x
value: 269
previous: 150
changed: true
```

**If step 4 fails**, run `c3biome doctor`. It prints `Up` or the reason. If an earlier step fails, fix its error first.

**5. See what changed.**

```sh
diff c3-demo/layouts/Start.json.bak c3-demo/layouts/Start.json | tr -d '\t'
```

```text
26c26
< "x": 150,
---
> "x": 269,
```

One line of the demo's layout file changed. `tr` only removes the indentation. To start again, go back to step 3 and use a new folder name.

<details>
<summary>Open the demo in Construct 3</summary>

```sh
construct3-biome-demo pack c3-demo c3-demo.c3p
```

Open `c3-demo.c3p` in the [Construct 3 editor](https://editor.construct.net/) and choose Preview. The file is an editor project, not a game export. This step is manual, and this repository has no recorded run of it.

</details>

<details>
<summary>Other commands and paths</summary>

- `c3biome list`, `c3biome describe set_node_property` and `c3biome skills` work before step 2.
- `c3biome` and `construct3-mcp` are the same program. Add `--json` to a call for JSON output.
- For the layer tree, run `c3biome call get_scene_tree '{"layout":"Start"}'`. The shortcut `c3biome tree` fails, because it cannot pass a layout name.
- `BIOME_CONSTRUCT3_PROJECT` takes a `.c3proj` file or the folder that holds it.
- Set `BIOME_CONSTRUCT3_UPSTREAM` if the server from step 2 is in another folder.

</details>

### Connect Your AI Client

For Claude Code, run this in the terminal from step 3:

```sh
claude mcp add construct3 \
  -e BIOME_CONSTRUCT3_PROJECT="$BIOME_CONSTRUCT3_PROJECT" \
  -- construct3-mcp serve --profile full
```

The entry belongs to the current folder, so start Claude Code there. Then ask a question that changes nothing:

```text
Where is each BiomeBlock in Start?
```

Check the answer. After step 4, the file has `Start/1` at x 269 and `Start/2` at x 480.

**For your own project**, close it in Construct 3 and go to its folder. A `.c3p` file is not accepted, so save it as a project folder first. Then run this, followed by the `claude mcp add` command above:

```sh
export BIOME_CONSTRUCT3_PROJECT="$PWD"
```

<details>
<summary>Other clients</summary>

Clients that start stdio servers from an `mcpServers` block can use this JSON. Cursor and desktop apps were not tested.

```json
{
  "mcpServers": {
    "construct3": {
      "command": "construct3-mcp",
      "args": ["serve", "--profile", "full"],
      "env": { "BIOME_CONSTRUCT3_PROJECT": "/absolute/path/to/project" }
    }
  }
}
```

Codex accepted the entry below, but no call was made from it:

```sh
codex mcp add construct3 --env BIOME_CONSTRUCT3_PROJECT=/absolute/path/to/project -- construct3-mcp serve --profile compact
```

`full` lists the ten Construct 3 tools. `compact`, the default, lists four general tools that find and run them.

If the tools appear but every call asks you to install Node.js, the client cannot find `node` on its `PATH`.

</details>

## What You Can Ask For

Your AI has ten [tools](docs/tools.md). Nine only read, and one moves an instance.

- **Get to know a project.** "Which layouts, event sheets and families does this project have?" [Long lists are cut](#limits-and-safety).
- **See what is in a layout.** "Show the layers of Start and what is on them." The tree shows three layer levels by default, five at most, and does not say when deeper ones are missing.
- **Look inside one item.** "Which image file does BiomeBlock use?" It also reads behaviors, instance variables, event sheets and families. [Images must be PNG](#limits-and-safety).
- **Find the right one of many.** "Which BiomeBlock instances are in the Start layout?" It searches one layout by object type or [tag](#limits-and-safety), sub-layers included. You get 20 rows by default, 50 at most.
- **Read a position, then move the instance.** "What are the X and Y of Start/2?" "Move the right-hand BiomeBlock in Start to x 500." The reply gives the old and the new value.

## An Outdated Write Is Refused

Your AI works from the last position it read, and you may have moved the block since. So every move names the coordinate it starts from.

The left block now stands at 269. Send a move that still expects 150:

```sh
c3biome call set_node_property '{
  "path": "Start/1", "prop": "x",
  "value": 375, "expected_value": 150
}'
```

```text
Stale coordinate for Start/1: expected 150.0, found 269
```

The file has 269, not 150, so nothing was written. The [recorded run](docs/recorded-run.md#4-send-a-move-that-still-expects-150) shows the same checksum before and after.

Biome compares with the file, so it does not matter who saved the newer value: you, Git or another agent. A new move has to expect the value in the file, so check the block before you retry.

Liauw Media's server can move instances on its own. This check is what Biome adds.

**This check cannot stop an open Construct 3 editor or another program from saving over the file later.** Close the project there while Biome writes.

## How It Works

![Your AI asks Biome to move a block to x 269. Biome compares the expected 150 with the 150 in the project file, writes 269, reads it back and answers. If the values differ, the write is refused.](docs/assets/how-it-works.svg)

1. Your AI client, or you in a terminal, names one instance, the new coordinate and the coordinate it last read.
2. Biome locks the folder against other Biome writers, reads the layout file and compares. No match, no write.
3. On a match, the open-source [Construct 3 MCP server by Liauw Media](https://github.com/liauw-media/construct3-mcp) writes the file. Biome starts it on your machine.
4. Biome reads the file again and returns the old and the new value. You reopen the project in Construct 3 to see it.

## Limits and Safety

- **Scope.** Biome changes X or Y of a placed instance, one value per call. It does not create objects, edit events, preview or export. Early version 0.1.0, installed from source.
- **Long lists.** The project overview names only the first ten object types, layouts and event sheets. The other names are the file names in `objectTypes/`, `layouts/` and `eventSheets/`, and the tools accept them. Families in subfolders are counted, but not named or read.
- **Long replies.** In the terminal and with `compact`, text over 16,000 bytes is cut, and the first line says so. Add `--json` in the terminal, or connect with `--profile full`.
- **JPEG images.** If an object type uses one, reading that type fails, or the reply names an old PNG with the same name.
- **Going back.** Write the `previous` value from the reply. `<layout>.json.bak` holds only the state before the last write, so keep the project in version control.
- **Tags.** They are split at commas only. For an instance tagged `enemy boss`, search for `*boss*`, not `boss`.
- **Systems.** Writes need macOS or Linux. On Windows they stop with a message, and reads are untested.
- **Access and cost.** Biome works with your permissions. Your AI client may send project data to its provider, which may charge you.

## When to Use Something Else

Checked December 25, 2026.

- **[Construct 3 MCP by Liauw Media](https://github.com/liauw-media/construct3-mcp)**, to edit events, objects or animations, or to work with a running game. It has 83 tools at the version pinned here, and it also moves instances. It keeps a backup, checks its writes and refuses one if the file changed during the call. Choose Biome to also refuse a move when the coordinate changed since your AI read it.
- **The Construct 3 editor**, when it is open and you want to move one object. Drag it.
- **[construct3-chef](https://github.com/GenvidTechnologies/construct3-chef)**, for scripted, repeatable project changes. It has its own project-wide change check.

## Contributing

For a bug, [open an issue](https://github.com/german-krasnikov/biome-construct3-mcp/issues) with the command and its reply. The [maintainer notes](AI/README.md) cover setup and tests. The [live playtest](tests/live/README.md) runs in the real editor on macOS.

## More from Biome

| Repository | What it does |
|---|---|
| [biome-html](https://github.com/german-krasnikov/biome-html) | Play browser games, including [Construct 3 games](https://german-krasnikov.github.io/biome-html/construct3/) |
| [unity-biome-mcp](https://github.com/german-krasnikov/unity-biome-mcp) | Edit and playtest an open Unity project from an AI client, a terminal or a chat in the editor |
| [biome-godot-mcp](https://github.com/german-krasnikov/biome-godot-mcp) | Read and edit an open Godot .NET scene from an AI client or a terminal |
| [biome-cocos-mcp](https://github.com/german-krasnikov/biome-cocos-mcp) | Edit Cocos Creator scenes and assets from an MCP client or a terminal |
| [biome-libgdx-mcp](https://github.com/german-krasnikov/biome-libgdx-mcp) | Inspect and edit a running libGDX desktop game |

## License

[MIT](LICENSE). The demo generator starts from Liauw Media's MIT-licensed Construct 3 fixture and copies it only into your local demo. Keep the [upstream MIT notice](https://github.com/liauw-media/construct3-mcp/blob/1eb4973e0d032fba794c719b1e3971cf71e188a3/LICENSE) with any copy of that material you pass on.
