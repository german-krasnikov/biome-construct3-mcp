"""Bind canonical scene tools to Construct's folder layout model."""

import asyncio
import json
import math
import os
import re
import unicodedata
from collections.abc import Iterator
from contextlib import asynccontextmanager
from fnmatch import fnmatchcase
from pathlib import Path

from .generated.policy import MAX_LABEL_LENGTH, MAX_RESULTS
from .generated.policy import POSITION_FIELDS as POSITION_KEYS
from .upstream import ConstructError, call, check_schema, connect

_ASSET_DIRS = ("fonts", "sounds", "music")
_ASSET_EXTS = {".ttf", ".otf", ".woff", ".woff2", ".ogg", ".mp3", ".wav", ".flac", ".webm"}


def _list_project_files(project_dir: Path) -> dict[str, list[str]]:
    """Return relative paths of font/sound/music assets under the project folder."""
    result: dict[str, list[str]] = {}
    for sub in _ASSET_DIRS:
        folder = project_dir / sub
        if folder.is_dir():
            paths = sorted(
                f"{sub}/{p.name}"
                for p in folder.iterdir()
                if p.is_file() and p.suffix.lower() in _ASSET_EXTS
            )
        else:
            paths = []
        result[sub] = paths
    return result


LAYOUT_TOOL = "get_layout_details"
UPDATE_TOOL = "update_instance"
OBJECT_TOOL = "get_object_details"
EVENTSHEET_TOOL = "get_eventsheet_details"
PROJECT_TOOL = "get_project_summary"


def project_file() -> Path:
    configured = os.environ.get("BIOME_CONSTRUCT3_PROJECT")
    path = Path(configured).expanduser() if configured else Path.cwd()
    if path.is_dir():
        candidates = sorted(path.glob("*.c3proj"))
        if len(candidates) != 1:
            raise ConstructError(
                "Set BIOME_CONSTRUCT3_PROJECT to an exact .c3proj file "
                "or a folder containing exactly one .c3proj."
            )
        path = candidates[0]
    if path.suffix.casefold() != ".c3proj" or not path.is_file():
        raise ConstructError(f"Construct folder project file not found: {path}")
    return path.resolve()


@asynccontextmanager
async def project_write_lock(project: Path):
    # A directory lock coordinates all Biome writes across server/CLI processes.
    # It does not coordinate with the editor or users of the upstream directly.
    try:
        import fcntl
    except ImportError as error:
        raise ConstructError("Construct writes require a macOS/Linux POSIX directory lock") from error
    fd = os.open(project.parent, os.O_RDONLY)
    try:
        try:
            async with asyncio.timeout(5):
                while True:
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        await asyncio.sleep(0.05)
        except TimeoutError as error:
            raise ConstructError("Another Biome process is writing this project") from error
        yield
    finally:
        os.close(fd)


def address(path: str) -> tuple[str, int]:
    layout, separator, uid = path.rpartition("/")
    if not separator or not layout or len(layout) > MAX_LABEL_LENGTH or len(uid) > 16 or (
        not uid.isascii() or not uid.isdecimal()
    ):
        raise ConstructError("Expected the layout/UID address returned by find_nodes")
    return layout, int(uid)


def instances(layout: dict) -> Iterator[tuple[str | None, dict]]:
    stack = [iter(layout.get("layers", []))]
    while stack:
        layer = next(stack[-1], None)
        if layer is None:
            stack.pop()
            continue
        for instance in layer.get("instances", []):
            yield layer.get("name"), instance
        if children := layer.get("subLayers"):
            stack.append(iter(children))
    for instance in layout.get("nonworld-instances", []):
        yield None, instance


def selected(layout: dict, uid: int) -> dict:
    found = None
    for _, instance in instances(layout):
        if type(instance.get("uid")) is int and instance["uid"] == uid:
            if found is not None:
                raise ConstructError(f"Duplicate UID {uid} in the selected layout")
            found = instance
    if found is None:
        raise ConstructError(f"No instance with UID {uid} in the selected layout")
    return found


def coordinate(value) -> bool:
    try:
        return type(value) in (float, int) and math.isfinite(value)
    except OverflowError:
        return False


def property_value(layout: dict, uid: int, prop: str):
    value = (selected(layout, uid).get("world") or {}).get(prop)
    if not coordinate(value):
        raise ConstructError(f"Instance UID {uid} has no finite world coordinate {prop!r}")
    return value


def check_property(prop: str) -> None:
    if prop not in POSITION_KEYS:
        raise ConstructError(f"Unsupported property. Choose {' or '.join(POSITION_KEYS)}")


# Characters that cannot appear in an image file name built from object/animation
# names.  Mirrors upstream png-generator.ts:invalidImageNameCharacter().
# src: construct3-upstream/src/construct3/png-generator.ts:122
_INVALID_NAME_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def _name_key(s: str) -> str:
    """NFC-normalize then lowercase.  Mirrors upstream names.ts:nameKey().
    src: construct3-upstream/src/construct3/names.ts:22
    """
    return unicodedata.normalize("NFC", s).lower()


def _build_image_index(images_dir: Path) -> dict[str, str]:
    """Index images/ filenames by _name_key for case- and NFC-insensitive lookup.
    Mirrors upstream animation-rename.ts:indexImageFiles() (key = nameKey(file)).
    src: construct3-upstream/src/construct3/animation-rename.ts:98
    """
    if not images_dir.is_dir():
        return {}
    return {_name_key(f.name): f.name for f in images_dir.iterdir() if f.is_file()}


def _guard_name(name: str, context: str) -> None:
    """Reject names that contain path-unsafe characters before any filesystem access.
    Mirrors upstream png-generator.ts:invalidImageNameCharacter().
    src: construct3-upstream/src/construct3/png-generator.ts:122
    """
    m = _INVALID_NAME_RE.search(name)
    if m:
        raise ConstructError(
            f"Path traversal rejected: invalid character {m.group()!r} in {context}"
        )


def _resolve_frame_image(
    images_dir: Path,
    project_root: Path,
    type_name: str,
    anim_name: str,
    frame_index: int,
    index: dict[str, str],
) -> str:
    """Guard traversal, then return 'images/<actual-filename>' via index lookup."""
    # character guard fires before any file I/O
    _guard_name(type_name, f"type name {type_name!r}")
    _guard_name(anim_name, f"animation name {anim_name!r}")
    stem = f"{type_name.lower()}-{anim_name.lower()}-{frame_index:03d}"
    # belt-and-suspenders containment check using Path.is_relative_to (not string prefix)
    resolved = (images_dir / f"{stem}.png").resolve()
    if not resolved.is_relative_to(project_root.resolve()):
        raise ConstructError(f"Path traversal rejected for type {type_name!r}")
    ctx = f"type {type_name!r}, animation {anim_name!r}, frame {frame_index}"
    actual = index.get(_name_key(f"{stem}.png"))
    if actual is None:
        raise ConstructError(f"Image not found for {ctx}: images/{stem}.png")
    return f"images/{actual}"


def _resolve_single_image(
    images_dir: Path,
    project_root: Path,
    type_name: str,
    index: dict[str, str],
) -> str:
    """Guard traversal, then return 'images/<actual-filename>' for single-image types."""
    _guard_name(type_name, f"type name {type_name!r}")
    name_lower = type_name.lower()
    resolved = (images_dir / f"{name_lower}.png").resolve()
    if not resolved.is_relative_to(project_root.resolve()):
        raise ConstructError(f"Path traversal rejected for type {type_name!r}")
    actual = index.get(_name_key(f"{name_lower}.png"))
    if actual is None:
        raise ConstructError(f"Image not found for type {type_name!r}: images/{name_lower}.png")
    return f"images/{actual}"


def _augment_animations_container(
    container: dict,
    images_dir: Path,
    project_root: Path,
    type_name: str,
    index: dict[str, str],
) -> dict:
    """Recursively augment {items, subfolders} container with imageFile on every frame.
    Mirrors upstream animation-rename.ts:everyAnimation() which recurses into subfolders.
    src: construct3-upstream/src/construct3/animation-rename.ts:357
    """
    new_items = []
    for anim in container.get("items", []):
        anim_name = anim.get("name", "")
        new_frames = [
            {**frame, "imageFile": _resolve_frame_image(
                images_dir, project_root, type_name, anim_name, i, index
            )}
            for i, frame in enumerate(anim.get("frames", []))
        ]
        new_items.append({**anim, "frames": new_frames})

    new_subfolders = [
        _augment_animations_container(folder, images_dir, project_root, type_name, index)
        for folder in container.get("subfolders", [])
    ]

    result = dict(container)
    if "items" in container:
        result["items"] = new_items
    if "subfolders" in container:
        result["subfolders"] = new_subfolders
    return result


def _augment_object_details(result: dict, project_root: Path) -> dict:
    type_name = result.get("name", "")
    images_dir = project_root / "images"

    if "animations" in result:
        index = _build_image_index(images_dir)
        new_anims = _augment_animations_container(
            result["animations"], images_dir, project_root, type_name, index
        )
        return {**result, "animations": new_anims}

    if "image" in result:
        index = _build_image_index(images_dir)
        rel = _resolve_single_image(images_dir, project_root, type_name, index)
        return {**result, "image": {**result["image"], "imageFile": rel}}

    return result


def build_layer_tree(layers: list[dict], depth: int) -> list[dict]:
    """Recursively convert upstream layers to a serializable tree, truncating at depth."""
    result = []
    for layer in layers:
        layer_instances = [
            {"uid": inst["uid"], "type": inst.get("type", ""), "tags": inst.get("tags", "")}
            for inst in layer.get("instances", [])
            if isinstance(inst.get("uid"), int)
        ]
        sub_layers = build_layer_tree(layer.get("subLayers", []), depth - 1) if depth > 1 else []
        result.append({"name": layer.get("name", ""), "instances": layer_instances, "sub_layers": sub_layers})
    return result


def _render_layer_node(node: dict, lines: list[str], indent: int, is_sublayer: bool) -> None:
    prefix = "  " * indent
    label = "Sublayer" if is_sublayer else "Layer"
    n = len(node["instances"])
    lines.append(f"{prefix}{label}: {node['name']} ({n} instances)")
    for inst in node["instances"]:
        lines.append(f"{prefix}  - {inst['type']} uid={inst['uid']} [{inst.get('tags', '')}]")
    for sub in node.get("sub_layers", []):
        _render_layer_node(sub, lines, indent + 1, is_sublayer=True)


def render_text_tree(layout_name: str, layers: list[dict]) -> str:
    """Produce a human-readable indented string of the layout tree."""
    lines = [f"Layout: {layout_name}"]
    for layer in layers:
        _render_layer_node(layer, lines, indent=1, is_sublayer=False)
    return "\n".join(lines)


class ConstructBridge:
    async def probe_status(self) -> dict:
        try:
            project = project_file()
            async with connect(project) as client:
                await check_schema(client, LAYOUT_TOOL, {"name": "string"})
                await check_schema(client, UPDATE_TOOL, {
                    "layoutName": "string", "uid": "integer",
                    **dict.fromkeys(POSITION_KEYS, "number"),
                })
                layouts = await call(client, "list_layouts")
            return {"state": "Up", "project": str(project), "layout_count": layouts["count"]}
        except (ConstructError, OSError) as error:
            return {"state": "Down", "error": str(error)}

    async def disconnect(self) -> None:
        """Operations manage their own short-lived stdio connections."""

    async def find(self, *, layout: str, pattern: str, limit: int) -> dict:
        if not layout or len(layout) > MAX_LABEL_LENGTH or len(pattern) > MAX_LABEL_LENGTH:
            raise ConstructError("Supply a layout and a short type or tag glob")
        if not 1 <= limit <= MAX_RESULTS:
            raise ConstructError(f"limit must be between 1 and {MAX_RESULTS}")
        async with connect(project_file()) as client:
            await check_schema(client, LAYOUT_TOOL, {"name": "string"})
            info = await call(client, LAYOUT_TOOL, name=layout)
        layout = info["name"]
        rows = []
        pattern = pattern.casefold()
        for layer, instance in instances(info):
            uid, instance_type = instance.get("uid"), instance.get("type")
            if type(uid) is not int or uid < 0 or not isinstance(instance_type, str):
                continue
            tags = [part.strip() for part in (instance.get("tags") or "").split(",") if part.strip()]
            if any(fnmatchcase(label.casefold(), pattern) for label in (instance_type, *tags)):
                if len(rows) == limit:
                    return {"nodes": rows, "truncated": True}
                rows.append({
                    "path": f"{layout}/{uid}", "type": instance_type[:MAX_LABEL_LENGTH],
                    "layer": layer[:MAX_LABEL_LENGTH] if layer else None,
                    "tags": ",".join(tags)[:MAX_LABEL_LENGTH],
                })
        return {"nodes": rows, "truncated": False}

    async def get_scene_tree(self, *, layout: str, depth: int, format: str) -> dict:
        if not layout or len(layout) > MAX_LABEL_LENGTH:
            raise ConstructError("Supply a layout name")
        if not 1 <= depth <= 5:
            raise ConstructError("depth must be between 1 and 5")
        if format not in ("text", "json"):
            raise ConstructError("format must be 'text' or 'json'")
        async with connect(project_file()) as client:
            await check_schema(client, LAYOUT_TOOL, {"name": "string"})
            info = await call(client, LAYOUT_TOOL, name=layout)
        layers = build_layer_tree(info.get("layers", []), depth)
        layout_name = info.get("name", layout)
        if format == "text":
            return {"layout": layout_name, "text": render_text_tree(layout_name, layers)}
        return {
            "layout": layout_name,
            "layers": layers,
            "nonworld_instance_count": len(info.get("nonworld-instances", [])),
        }

    async def get_node_components(self, *, path: str) -> dict:
        layout_name, uid = address(path)
        async with connect(project_file()) as client:
            await check_schema(client, LAYOUT_TOOL, {"name": "string"})
            info = await call(client, LAYOUT_TOOL, name=layout_name)
            instance = selected(info, uid)
            type_name = instance.get("type")
            if not isinstance(type_name, str):
                raise ConstructError(f"Instance UID {uid} has no object type")
            await check_schema(client, OBJECT_TOOL, {"name": "string"})
            type_info = await call(client, OBJECT_TOOL, name=type_name)
        return {
            "path": path,
            "type": type_name,
            "plugin_id": type_info.get("plugin-id", ""),
            "behavior_types": [
                {"name": bt["name"], "behavior_id": bt["behaviorId"]}
                for bt in type_info.get("behaviorTypes", [])
            ],
            "instance_variables": [
                {"name": iv["name"], "type": iv["type"], "desc": iv.get("desc", "")}
                for iv in type_info.get("instanceVariables", [])
            ],
            "effect_types": type_info.get("effectTypes", []),
        }

    async def read_property(self, *, path: str, prop: str) -> dict:
        layout, uid = address(path)
        check_property(prop)
        async with connect(project_file()) as client:
            await check_schema(client, LAYOUT_TOOL, {"name": "string"})
            info = await call(client, LAYOUT_TOOL, name=layout)
        return {"path": path, "prop": prop, "value": property_value(info, uid, prop)}

    async def get_project_summary(self) -> dict:
        """Return project metadata via upstream, augmented with savedWithRelease.

        Recorded reason: upstream get_project_summary omits savedWithRelease from
        the project.c3proj metadata object; we read the one file project_file()
        already resolves to add this single field to the returned payload.
        """
        project = project_file()
        async with connect(project) as client:
            await check_schema(client, PROJECT_TOOL, {})
            result = await call(client, PROJECT_TOOL)
        try:
            c3proj_data = json.loads(project.read_text(encoding="utf-8"))
            saved_with_release = c3proj_data.get("savedWithRelease")
        except (OSError, ValueError):
            saved_with_release = None
        if saved_with_release is not None:
            result = {**result, "savedWithRelease": saved_with_release}
        result = {**result, "files": _list_project_files(project.parent)}
        # Augment lists with family names (read from families/ directory).
        families_dir = project.parent / "families"
        if families_dir.is_dir():
            family_names = sorted(
                p.stem for p in families_dir.iterdir()
                if p.suffix == ".json" and p.is_file()
            )
            lists = result.get("lists", {})
            if isinstance(lists, dict):
                result = {**result, "lists": {**lists, "families": family_names}}
        return result

    async def get_layout_details(self, *, name: str) -> dict:
        """Return full layout data (layers + instances) via upstream get_layout_details."""
        if not name or len(name) > MAX_LABEL_LENGTH:
            raise ConstructError("Supply a layout name")
        async with connect(project_file()) as client:
            await check_schema(client, LAYOUT_TOOL, {"name": "string"})
            return await call(client, LAYOUT_TOOL, name=name)

    async def get_object_details(self, *, name: str) -> dict:
        """Return object type details via upstream get_object_details, with imageFile on each frame."""
        if not name or len(name) > MAX_LABEL_LENGTH:
            raise ConstructError("Supply an object type name")
        project = project_file()
        async with connect(project) as client:
            await check_schema(client, OBJECT_TOOL, {"name": "string"})
            result = await call(client, OBJECT_TOOL, name=name)
        return _augment_object_details(result, project.parent)

    async def get_eventsheet_details(self, *, name: str) -> dict:
        """Return full event sheet data via upstream get_eventsheet_details."""
        if not name or len(name) > MAX_LABEL_LENGTH:
            raise ConstructError("Supply an event sheet name")
        async with connect(project_file()) as client:
            await check_schema(client, EVENTSHEET_TOOL, {"name": "string"})
            return await call(client, EVENTSHEET_TOOL, name=name)

    async def _get_family_impl(self, *, name: str) -> dict:
        # Family files not exposed by upstream; direct read of project-relative path
        # confirmed in C3 folder layout (families/<name>.json).
        if not name or len(name) > MAX_LABEL_LENGTH:
            raise ConstructError("Supply a family name")
        # Reject any name containing path separators, NUL, or dot-dot segments
        # before touching the filesystem (path traversal guard).
        if "/" in name or "\\" in name or "\x00" in name or ".." in name.split("/"):
            raise ConstructError(f"Invalid family name: {name!r}")
        project = project_file()
        families_root = (project.parent / "families").resolve()
        family_path = (families_root / f"{name}.json").resolve()
        # Containment check: resolved path must stay inside families_root
        if not str(family_path).startswith(str(families_root) + os.sep) and family_path != families_root:
            raise ConstructError(f"Invalid family name: {name!r}")
        if not family_path.is_file():
            raise ConstructError(f"Family not found: {name}")
        try:
            data = json.loads(family_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise ConstructError(f"Cannot read family {name}: {error}") from error
        return {
            "name": data.get("name", name),
            "pluginId": data.get("plugin-id", ""),
            "members": data.get("members", []),
            "instanceVariables": data.get("instanceVariables", []),
            "behaviors": [
                {"behaviorId": bt["behaviorId"], "name": bt["name"]}
                for bt in data.get("behaviorTypes", [])
            ],
        }

    async def write_property(self, *, path: str, prop: str, value: float, expected_value: float) -> dict:
        layout, uid = address(path)
        check_property(prop)
        if not coordinate(value) or not coordinate(expected_value):
            raise ConstructError("Both coordinates must be finite JSON numbers")
        project = project_file()
        async with project_write_lock(project), connect(project) as client:
            await check_schema(client, LAYOUT_TOOL, {"name": "string"})
            info = await call(client, LAYOUT_TOOL, name=layout)
            previous = property_value(info, uid, prop)
            if previous != expected_value:
                raise ConstructError(f"Stale coordinate for {path}: expected {expected_value}, found {previous}")
            if previous == value:
                return {"path": path, "prop": prop, "value": previous, "changed": False}
            await check_schema(client, UPDATE_TOOL, {"layoutName": "string", "uid": "integer", prop: "number"})
            updated = await call(client, UPDATE_TOOL, layoutName=info["name"], uid=uid, **{prop: value})
            if updated.get("success") is not True:
                raise ConstructError("Upstream did not confirm the project write")
            reread = await call(client, LAYOUT_TOOL, name=layout)
            actual = property_value(reread, uid, prop)
            if actual != value:
                raise ConstructError(f"Upstream write was not visible on readback for {path}")
        return {"path": path, "prop": prop, "value": actual, "previous": previous, "changed": True}
