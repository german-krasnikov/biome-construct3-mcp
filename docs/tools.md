# Construct 3 tool catalog

| Command | Effect | Purpose |
| --- | --- | --- |
| `find_nodes(layout, pattern, limit)` | RO | Find placed instances by object type or instance tag in one Construct 3 layout. |
| `get_node_property(path, prop)` | RO | Read one world coordinate of a placed Construct 3 instance. |
| `set_node_property(path, prop, value, expected_value)` | RW_IDEM | Write one world coordinate to a folder project if it still has the expected value. |
| `get_scene_tree(layout, depth, format)` | RO | Return the layer/sublayer/instance hierarchy of a Construct 3 layout. |
| `get_node_components(path)` | RO | Return the behaviors, instance variables and effects that the object type of a placed instance declares. What a family adds is not included. |
| `get_project()` | RO | Return project metadata: viewport dimensions, firstLayout name, C3 release, addon counts, family names, and the first 10 object type, layout and event sheet names. |
| `get_layout(name)` | RO | Return a layout file: size, layers and all placed instances with position, size, angle, initial animation and frame, and instance variable values. |
| `get_object_type(name)` | RO | Return an object type: plugin ID, instance variables, behaviors, animations, frames and image files. JPEG images are not supported. |
| `get_event_sheet(name)` | RO | Return a full event sheet as raw JSON data. |
| `get_family(name)` | RO | Return a family: member object type names, shared instance variables, shared behaviors. |
