# Recorded Run

The film on the [start page](../README.md) illustrates these commands. They ran in a terminal on macOS on December 25, 2026, against a fresh demo project. No AI client and no Construct 3 editor took part.

| Part | Version |
|---|---|
| Biome MCP for Construct 3 | commit `5b924b9` |
| [Construct 3 MCP server by Liauw Media](https://github.com/liauw-media/construct3-mcp), which writes the file | commit `1eb4973e0d032fba794c719b1e3971cf71e188a3` |

To repeat the run, do steps 1 to 3 of the [quick start](../README.md#quick-start) with a new demo folder. The replies below are complete, except for the start-up and log lines that also appear in the terminal.

## 1. Find the Blocks

```sh
c3biome call find_nodes '{"layout":"Start","pattern":"BiomeBlock"}'
```

```text
nodes: path	type	layer	tags
Start/1	BiomeBlock	Layer 0	biome_target
Start/2	BiomeBlock	Layer 0	biome_reference
truncated: false
```

## 2. Read the Left Block

```sh
c3biome call get_node_property '{"path":"Start/1","prop":"x"}'
```

```text
path: Start/1
prop: x
value: 150
```

## 3. Move It to 269

```sh
c3biome call set_node_property '{"path":"Start/1","prop":"x","value":269,"expected_value":150}'
```

```text
path: Start/1
prop: x
value: 269
previous: 150
changed: true
```

## 4. Send a Move That Still Expects 150

```sh
c3biome call set_node_property '{"path":"Start/1","prop":"x","value":375,"expected_value":150}'
```

```text
Stale coordinate for Start/1: expected 150.0, found 269
```

The command ended with exit code 1. `shasum` gave the same value for `layouts/Start.json` before and after it: `7c19b325c9af6874ceadd3f5cc70c7016d2ceb23`. Your demo will have another value, because its IDs are random.

## 5. Read Both Blocks Again

```sh
c3biome call get_node_property '{"path":"Start/1","prop":"x"}'
```

```text
path: Start/1
prop: x
value: 269
```

```sh
c3biome call get_node_property '{"path":"Start/2","prop":"x"}'
```

```text
path: Start/2
prop: x
value: 480
```

## 6. Compare the Files

`Start.json.bak` is the copy that the file writer kept from before the move.

```sh
diff c3-demo/layouts/Start.json.bak c3-demo/layouts/Start.json
```

```text
26c26
< 						"x": 150,
---
> 						"x": 269,
```

## What the Picture Changes

- The two requests in the film are examples of what you would ask an AI client. The recorded calls were typed in a terminal.
- The block slides in the picture. In the file, the value changes in one write.
- The demo's token and score are left out, and the vertical positions are not to scale. The right edge of the layout is cropped.
- The film shortens the replies. The error is quoted in full.
