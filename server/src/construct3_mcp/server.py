"""Register the generated Construct 3 catalog on the common engine surface."""

from biome_editor.engine_profile import create_engine_server, register_engine_surface

from .bridge import ConstructBridge
from .generated.tools import TOOL_SPECS, register_all
from .runtime import invoke
from .skills import BATCH_SKILL


def create_server(bridge: ConstructBridge | None = None, *, compact: bool = False):
    server = create_engine_server("biome-construct3-mcp", catalog=TOOL_SPECS, compact=compact)
    register_all(server, bridge if bridge is not None else ConstructBridge(), invoke)
    register_engine_surface(server, batch=BATCH_SKILL)
    return server
