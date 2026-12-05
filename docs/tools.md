# Construct 3 tool catalog

| Command | Effect | Purpose |
| --- | --- | --- |
| `find_nodes(layout, pattern, limit)` | RO | Find placed instances by object type or instance tag in one Construct 3 layout. |
| `get_node_property(path, prop)` | RO | Read one world coordinate of a placed Construct 3 instance. |
| `set_node_property(path, prop, value, expected_value)` | RW_IDEM | Write one world coordinate to a folder project if it still has the expected value. |
| `get_scene_tree(layout, depth, format)` | RO | Return the layer/sublayer/instance hierarchy of a Construct 3 layout. |
| `get_node_components(path)` | RO | Return behaviors, instance variables, and effects for a placed instance. |
