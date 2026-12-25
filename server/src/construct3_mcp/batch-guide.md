# Inspect and edit a Construct 3 folder project

Set BIOME_CONSTRUCT3_PROJECT to the .c3proj or its directory. If you do not know
the layout name, call get_project first. It names the first ten layouts. In full
MCP, call find_nodes with an exact layout and a type or instance tag glob.
In compact MCP use discover_tools and tool_help for details, read_game_tool for
the reading tools, and edit_game_tool for set_node_property.

Read x or y by the returned layout/UID address. To change one coordinate, pass
the observed coordinate as expected_value. A stale coordinate is an error.
Reread the instance before deciding whether to retry.

Biome edits folder files, not a loaded editor session. Close and reopen the
edited copy before preview. Preview/export is not a Biome tool.
