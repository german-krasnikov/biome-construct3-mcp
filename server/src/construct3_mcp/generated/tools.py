# Generated from scene-tools.biome by Biome DSL. Do not edit.
from typing import Annotated

from fastmcp.tools import ToolResult
from mcp_types import ToolAnnotations
from pydantic import Field, StrictFloat, StrictInt, StrictStr

TOOL_SPECS = {'find_nodes': {'category': 'SCENE',
                'summary': 'Find placed instances by object type or instance '
                           'tag in one Construct 3 layout.',
                'effect': 'RO',
                'tags': [],
                'args': {'layout': {'type': 'string', 'required': True},
                         'pattern': {'type': 'string',
                                     'required': False,
                                     'default': '*'},
                         'limit': {'type': 'int',
                                   'required': False,
                                   'default': 20}}},
 'get_node_property': {'category': 'PROPERTIES',
                       'summary': 'Read one world coordinate of a placed '
                                  'Construct 3 instance.',
                       'effect': 'RO',
                       'tags': [],
                       'args': {'path': {'type': 'string', 'required': True},
                                'prop': {'type': 'string', 'required': True}}},
 'set_node_property': {'category': 'PROPERTIES',
                       'summary': 'Write one world coordinate to a folder '
                                  'project if it still has the expected value.',
                       'effect': 'RW_IDEM',
                       'tags': [],
                       'args': {'path': {'type': 'string', 'required': True},
                                'prop': {'type': 'string', 'required': True},
                                'value': {'type': 'float', 'required': True},
                                'expected_value': {'type': 'float',
                                                   'required': True}}},
 'get_scene_tree': {'category': 'SCENE',
                    'summary': 'Return the layer/sublayer/instance hierarchy '
                               'of a Construct 3 layout.',
                    'effect': 'RO',
                    'tags': [],
                    'args': {'layout': {'type': 'string', 'required': True},
                             'depth': {'type': 'int',
                                       'required': False,
                                       'default': 3},
                             'format': {'type': 'string',
                                        'required': False,
                                        'default': 'text'}}},
 'get_node_components': {'category': 'SCENE',
                         'summary': 'Return the behaviors, instance variables '
                                    'and effects that the object type of a '
                                    'placed instance declares. What a family '
                                    'adds is not included.',
                         'effect': 'RO',
                         'tags': [],
                         'args': {'path': {'type': 'string',
                                           'required': True}}},
 'get_project': {'category': 'SCENE',
                 'summary': 'Return project metadata: viewport dimensions, '
                            'firstLayout name, C3 release, addon counts, '
                            'family names, and the first 10 object type, '
                            'layout and event sheet names.',
                 'effect': 'RO',
                 'tags': [],
                 'args': {}},
 'get_layout': {'category': 'SCENE',
                'summary': 'Return a layout file: size, layers and all placed '
                           'instances with position, size, angle, initial '
                           'animation and frame, and instance variable values.',
                'effect': 'RO',
                'tags': [],
                'args': {'name': {'type': 'string', 'required': True}}},
 'get_object_type': {'category': 'SCENE',
                     'summary': 'Return an object type: plugin ID, instance '
                                'variables, behaviors, animations, frames and '
                                'image files. JPEG images are not supported.',
                     'effect': 'RO',
                     'tags': [],
                     'args': {'name': {'type': 'string', 'required': True}}},
 'get_event_sheet': {'category': 'SCENE',
                     'summary': 'Return a full event sheet as raw JSON data.',
                     'effect': 'RO',
                     'tags': [],
                     'args': {'name': {'type': 'string', 'required': True}}},
 'get_family': {'category': 'SCENE',
                'summary': 'Return a family: member object type names, shared '
                           'instance variables, shared behaviors.',
                'effect': 'RO',
                'tags': [],
                'args': {'name': {'type': 'string', 'required': True}}}}


def register_all(server, bridge, invoke) -> None:
    @server.tool(
        description='Find placed instances by object type or instance tag in one Construct 3 layout.',
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=False,
        ),
    )
    async def find_nodes(
        *,
        layout: Annotated[StrictStr, Field(description='Exact layout name')],
        pattern: Annotated[StrictStr, Field(description='Case-insensitive object type or individual tag glob')] = '*',
        limit: Annotated[StrictInt, Field(description='Maximum matching rows to return')] = 20,
    ) -> ToolResult:
        return await invoke(bridge.find, layout=layout, pattern=pattern, limit=limit)

    @server.tool(
        description='Read one world coordinate of a placed Construct 3 instance.',
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=False,
        ),
    )
    async def get_node_property(
        *,
        path: Annotated[StrictStr, Field(description='Instance address returned by find_nodes (layout/UID)')],
        prop: Annotated[StrictStr, Field(description='World coordinate name')],
    ) -> ToolResult:
        return await invoke(bridge.read_property, path=path, prop=prop)

    @server.tool(
        description='Write one world coordinate to a folder project if it still has the expected value.',
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=False,
        ),
    )
    async def set_node_property(
        *,
        path: Annotated[StrictStr, Field(description='Instance address returned by find_nodes (layout/UID)')],
        prop: Annotated[StrictStr, Field(description='World coordinate name')],
        value: Annotated[StrictFloat, Field(description='New finite coordinate', allow_inf_nan=False)],
        expected_value: Annotated[StrictFloat, Field(description='Finite coordinate from the most recent read', allow_inf_nan=False)],
    ) -> ToolResult:
        return await invoke(bridge.write_property, path=path, prop=prop, value=value, expected_value=expected_value)

    @server.tool(
        description='Return the layer/sublayer/instance hierarchy of a Construct 3 layout.',
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=False,
        ),
    )
    async def get_scene_tree(
        *,
        layout: Annotated[StrictStr, Field(description='Exact layout name')],
        depth: Annotated[StrictInt, Field(description='Maximum nesting depth (1-5)')] = 3,
        format: Annotated[StrictStr, Field(description='Output format: text or json')] = 'text',
    ) -> ToolResult:
        return await invoke(bridge.get_scene_tree, layout=layout, depth=depth, format=format)

    @server.tool(
        description='Return the behaviors, instance variables and effects that the object type of a placed instance declares. What a family adds is not included.',
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=False,
        ),
    )
    async def get_node_components(
        *,
        path: Annotated[StrictStr, Field(description='Instance address returned by find_nodes (layout/UID)')],
    ) -> ToolResult:
        return await invoke(bridge.get_node_components, path=path)

    @server.tool(
        description='Return project metadata: viewport dimensions, firstLayout name, C3 release, addon counts, family names, and the first 10 object type, layout and event sheet names.',
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=False,
        ),
    )
    async def get_project(
    ) -> ToolResult:
        return await invoke(bridge.get_project_summary)

    @server.tool(
        description='Return a layout file: size, layers and all placed instances with position, size, angle, initial animation and frame, and instance variable values.',
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=False,
        ),
    )
    async def get_layout(
        *,
        name: Annotated[StrictStr, Field(description='Exact layout name')],
    ) -> ToolResult:
        return await invoke(bridge.get_layout_details, name=name)

    @server.tool(
        description='Return an object type: plugin ID, instance variables, behaviors, animations, frames and image files. JPEG images are not supported.',
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=False,
        ),
    )
    async def get_object_type(
        *,
        name: Annotated[StrictStr, Field(description='Exact object type name')],
    ) -> ToolResult:
        return await invoke(bridge.get_object_details, name=name)

    @server.tool(
        description='Return a full event sheet as raw JSON data.',
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=False,
        ),
    )
    async def get_event_sheet(
        *,
        name: Annotated[StrictStr, Field(description='Exact event sheet name')],
    ) -> ToolResult:
        return await invoke(bridge.get_eventsheet_details, name=name)

    @server.tool(
        description='Return a family: member object type names, shared instance variables, shared behaviors.',
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=False,
        ),
    )
    async def get_family(
        *,
        name: Annotated[StrictStr, Field(description='Exact family name')],
    ) -> ToolResult:
        return await invoke(bridge._get_family_impl, name=name)
