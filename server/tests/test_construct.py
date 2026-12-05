"""Canonical adapter tests, including a real nested stdio round trip."""

import asyncio
import json
import os
import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4
from zipfile import ZipFile

import pytest
from construct3_mcp.bridge import (
    ConstructBridge,
    address,
    build_layer_tree,
    property_value,
    render_text_tree,
)
from construct3_mcp.demo import generate, pack
from construct3_mcp.upstream import ConstructError
from fastmcp import Client
from fastmcp.client.transports import StdioTransport


def test_native_address_and_nested_layout():
    layout = {"layers": [{"subLayers": [{"instances": [{"uid": 0, "world": {"x": 17}}]}]}]}
    assert address("My Layout/0") == ("My Layout", 0)
    assert property_value(layout, 0, "x") == 17
    with pytest.raises(ConstructError, match="layout/UID"):
        address("My Layout/no")
    with pytest.raises(ConstructError, match="no finite"):
        property_value(layout, 0, "y")
    layout["nonworld-instances"] = [{"uid": 0}]
    with pytest.raises(ConstructError, match="Duplicate"):
        property_value(layout, 0, "x")


def command(*args, cwd):
    return subprocess.run(
        [sys.executable, "-m", "construct3_mcp", *args], cwd=cwd,
        capture_output=True, check=False, text=True, timeout=30,
    )


def test_cli_offline(tmp_path, monkeypatch):
    monkeypatch.setenv("BIOME_CONSTRUCT3_PROJECT", str(tmp_path / "not-present.c3proj"))
    assert command("list", cwd=tmp_path).stdout.splitlines() == [
        "find_nodes", "get_node_components", "get_node_property",
        "get_scene_tree", "set_node_property",
    ]
    assert "expected_value" in command("describe", "set_node_property", cwd=tmp_path).stdout
    assert "construct3-scene" in command("skills", cwd=tmp_path).stdout
    doctor = command("doctor", cwd=tmp_path)
    assert doctor.returncode == 1
    assert json.loads(doctor.stdout)["state"] == "Down"
    invalid = command("call", "find_nodes", "[]", cwd=tmp_path)
    assert invalid.returncode != 0
    assert "JSON object" in invalid.stderr


# ── Batch 1: pure helpers ──────────────────────────────────────────────────

def test_build_layer_tree_flat():
    layers = [{"name": "BG", "instances": [{"uid": 1, "type": "Sprite", "tags": ""}]}]
    result = build_layer_tree(layers, depth=3)
    assert len(result) == 1
    assert result[0]["name"] == "BG"
    assert result[0]["instances"][0]["uid"] == 1
    assert result[0]["sub_layers"] == []


def test_build_layer_tree_depth_limit():
    layers = [{
        "name": "Root",
        "instances": [],
        "subLayers": [{
            "name": "Child",
            "instances": [{"uid": 10, "type": "Sprite", "tags": ""}],
            "subLayers": [{"name": "GrandChild", "instances": [], "subLayers": []}],
        }],
    }]
    result = build_layer_tree(layers, depth=2)
    assert result[0]["sub_layers"][0]["sub_layers"] == []


def test_build_layer_tree_nonworld_excluded():
    # helper must not crash when given an empty list
    result = build_layer_tree([], depth=3)
    assert result == []


def test_render_text_tree_indentation():
    layers = [{
        "name": "BG",
        "instances": [
            {"uid": 1, "type": "Sprite", "tags": ""},
            {"uid": 2, "type": "Enemy", "tags": ""},
        ],
        "sub_layers": [],
    }]
    text = render_text_tree("TestLayout", layers)
    assert text.startswith("Layout: TestLayout\n")
    assert "  Layer: BG (2 instances)" in text
    assert "    - Sprite uid=1 []" in text


def test_render_text_tree_tags():
    layers = [{
        "name": "BG",
        "instances": [{"uid": 5, "type": "Sprite", "tags": "biome_target"}],
        "sub_layers": [],
    }]
    text = render_text_tree("TestLayout", layers)
    assert "[biome_target]" in text


# ── Batch 2: bridge validation ─────────────────────────────────────────────

def test_get_scene_tree_validates_depth():
    bridge = ConstructBridge()
    with pytest.raises(ConstructError, match="depth must be between 1 and 5"):
        asyncio.run(bridge.get_scene_tree(layout="L", depth=0, format="text"))
    with pytest.raises(ConstructError, match="depth must be between 1 and 5"):
        asyncio.run(bridge.get_scene_tree(layout="L", depth=6, format="text"))


def test_get_scene_tree_validates_format():
    bridge = ConstructBridge()
    with pytest.raises(ConstructError, match="format must be 'text' or 'json'"):
        asyncio.run(bridge.get_scene_tree(layout="L", depth=3, format="xml"))


def test_get_scene_tree_validates_layout():
    bridge = ConstructBridge()
    with pytest.raises(ConstructError, match="Supply a layout name"):
        asyncio.run(bridge.get_scene_tree(layout="", depth=3, format="text"))


def test_get_node_components_invalid_path():
    bridge = ConstructBridge()
    with pytest.raises(ConstructError, match="layout/UID"):
        asyncio.run(bridge.get_node_components(path="bad"))


# ── Batch 3: integration with mocked upstream ─────────────────────────────

_MOCK_LAYOUT = {
    "name": "Start",
    "layers": [{
        "name": "BG",
        "instances": [{"uid": 1, "type": "BiomeBlock", "tags": "biome_target", "world": {"x": 150}}],
        "subLayers": [],
    }],
    "nonworld-instances": [],
}

_MOCK_TYPE = {
    "name": "BiomeBlock",
    "plugin-id": "Sprite",
    "behaviorTypes": [{"behaviorId": "Platform", "name": "Platform", "sid": 1}],
    "instanceVariables": [{"name": "health", "type": "number", "desc": "", "sid": 2}],
    "effectTypes": [],
}


def _patch_upstream(monkeypatch, layout_data, type_data=None):
    @asynccontextmanager
    async def mock_connect(project):
        yield MagicMock()

    async def mock_call(client, tool_name, /, **args):
        return layout_data if tool_name == "get_layout_details" else (type_data or {})

    async def mock_check_schema(client, tool_name, schema):
        pass

    monkeypatch.setattr("construct3_mcp.bridge.connect", mock_connect)
    monkeypatch.setattr("construct3_mcp.bridge.call", mock_call)
    monkeypatch.setattr("construct3_mcp.bridge.check_schema", mock_check_schema)
    monkeypatch.setattr("construct3_mcp.bridge.project_file", lambda: Path("/fake/project.c3proj"))


def test_get_scene_tree_text_format(monkeypatch):
    _patch_upstream(monkeypatch, _MOCK_LAYOUT)
    result = asyncio.run(ConstructBridge().get_scene_tree(layout="Start", depth=3, format="text"))
    assert result["layout"] == "Start"
    assert "Layer: BG" in result["text"]


def test_get_scene_tree_json_format(monkeypatch):
    _patch_upstream(monkeypatch, _MOCK_LAYOUT)
    result = asyncio.run(ConstructBridge().get_scene_tree(layout="Start", depth=3, format="json"))
    assert result["layers"][0]["name"] == "BG"
    assert result["layers"][0]["instances"][0]["uid"] == 1


def test_get_node_components_full(monkeypatch):
    layout = {
        "name": "Start",
        "layers": [{"name": "L", "instances": [{"uid": 42, "type": "Enemy", "tags": ""}], "subLayers": []}],
        "nonworld-instances": [],
    }
    _patch_upstream(monkeypatch, layout, _MOCK_TYPE)
    result = asyncio.run(ConstructBridge().get_node_components(path="Start/42"))
    assert result["type"] == "Enemy"
    assert result["plugin_id"] == "Sprite"
    assert result["behavior_types"][0]["behavior_id"] == "Platform"
    assert result["instance_variables"][0]["name"] == "health"


def test_get_node_components_missing_type(monkeypatch):
    layout = {
        "name": "Start",
        "layers": [{"name": "L", "instances": [{"uid": 99}], "subLayers": []}],
        "nonworld-instances": [],
    }
    _patch_upstream(monkeypatch, layout)
    with pytest.raises(ConstructError, match="has no object type"):
        asyncio.run(ConstructBridge().get_node_components(path="Start/99"))


def read_layout_file(project: Path) -> dict:
    layout = json.loads((project / "layouts/Start.json").read_text())
    return {
        instance["tags"]: instance["world"]["x"]
        for layer in layout["layers"]
        for instance in layer["instances"]
    }


def session(profile, project):
    return Client(
        StdioTransport(
            sys.executable, ["-m", "construct3_mcp", "serve", "--profile", profile],
            env={**os.environ, "BIOME_CONSTRUCT3_PROJECT": str(project)},
            cwd=str(project.parent),
        ),
        timeout=30,
    )


@pytest.mark.live
def test_editor_archive_declares_executable_main(tmp_path):
    supplied = os.environ.get("BIOME_CONSTRUCT3_TEST_ARCHIVE")
    if supplied:
        archive = Path(supplied)
    else:
        folder = asyncio.run(generate(tmp_path / "demo")).parent
        archive = tmp_path / "demo.c3p"
        pack(folder, archive)
    with ZipFile(archive) as reader:
        project = json.loads(reader.read("project.c3proj"))
        [script] = project["rootFileFolders"]["script"]["items"]
        # Construct r506+ uses script-info, not file-info. A script may be
        # present in the archive and still never execute in Play preview.
        assert script.get("script-info", {}).get("purpose") == "main"
        assert f"scripts/{script['name']}" in reader.namelist()


@pytest.mark.live
def test_demo_through_full_and_compact_stdio(tmp_path):
    async def workflow():
        project = (await generate(tmp_path / "demo")).parent
        original = read_layout_file(project)
        assert original["biome_target"] == 150
        assert original["biome_reference"] == 480
        archive = tmp_path / "original.c3p"
        pack(project, archive)
        value = 166 + (uuid4().int % 200)

        async with session("full", project) as client:
            tools = {tool.name: tool for tool in await client.list_tools()}
            assert {"find_nodes", "get_node_property", "set_node_property"} <= tools.keys()
            schema = tools["set_node_property"].input_schema
            assert schema["additionalProperties"] is False
            assert set(schema["required"]) == {"path", "prop", "value", "expected_value"}
            assert tools["get_node_property"].annotations.read_only_hint
            assert tools["set_node_property"].annotations.idempotent_hint

            result = await client.call_tool("find_nodes", {"layout": "Start", "pattern": "BiomeBlock"})
            rows = {node["tags"]: node for node in result.structured_content["nodes"]}
            target, other = rows["biome_target"], rows["biome_reference"]
            assert target["path"] != other["path"]
            assert target["type"] == other["type"] == "BiomeBlock"

            found = await client.call_tool("find_nodes", {"layout": "Start", "pattern": "*", "limit": 1})
            assert found.structured_content["truncated"] is True
            assert len(found.structured_content["nodes"]) == 1

            args = {"path": target["path"], "prop": "x"}
            before = await client.call_tool("get_node_property", args)
            assert before.structured_content["value"] == original["biome_target"]
            write = {**args, "value": value, "expected_value": before.structured_content["value"]}
            malformed = await client.call_tool(
                "set_node_property", {**write, "value": "NaN"}, raise_on_error=False,
            )
            assert malformed.is_error
            assert read_layout_file(project) == original
            updated = await client.call_tool("set_node_property", write)
            assert updated.structured_content["value"] == value
            assert updated.structured_content["changed"] is True
            stale = await client.call_tool("set_node_property", {**write, "value": value + 1}, raise_on_error=False)
            assert stale.is_error and "Stale coordinate" in stale.content[0].text
            noop = await client.call_tool("set_node_property", {**write, "expected_value": value})
            assert noop.structured_content["changed"] is False

        assert read_layout_file(project) == {**original, "biome_target": value}
        fresh_archive = tmp_path / "fresh.c3p"
        pack(project, fresh_archive)
        for packaged, pos in ((archive, original["biome_target"]), (fresh_archive, value)):
            with ZipFile(packaged) as reader:
                assert all(".bak" not in name for name in reader.namelist())
                assert "scripts/biome-demo.js" in reader.namelist()
                layout = json.loads(reader.read("layouts/Start.json"))
                assert next(
                    inst for inst in layout["layers"][0]["instances"] if inst["tags"] == "biome_target"
                )["world"]["x"] == pos

        async with session("compact", project) as client:
            assert {tool.name for tool in await client.list_tools()} == {
                "discover_tools", "tool_help", "read_game_tool", "edit_game_tool",
            }

            async def wrapped(name, tool, payload):
                reply = await client.call_tool(name, {"tool": tool, "args": payload, "output": "json"})
                return json.loads(reply.content[0].text)

            refreshed = await wrapped("read_game_tool", "get_node_property", args)
            assert refreshed["value"] == value
            untouched = await wrapped(
                "read_game_tool", "get_node_property", {"path": other["path"], "prop": "x"},
            )
            assert untouched["value"] == original["biome_reference"]
            compact_saved = await wrapped("edit_game_tool", "set_node_property", {
                **args, "value": value + 2, "expected_value": value,
            })
            assert compact_saved["value"] == value + 2
        assert read_layout_file(project) == {**original, "biome_target": value + 2}

    asyncio.run(workflow())
