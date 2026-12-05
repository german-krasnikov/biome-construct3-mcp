"""Build a playable local fixture from the upstream editor-format seed."""

import argparse
import asyncio
import json
import shutil
import struct
import sys
import tempfile
from base64 import b64encode
from importlib.resources import files
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
from zlib import compress, crc32

from .generated.demo import DEMO_RECORDS
from .upstream import ConstructError, call, connect, upstream_root


def png(color: list[int], size: int = 16) -> str:
    """Encode a small solid sprite with the standard library."""
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc32(tag + data))

    image = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", compress((b"\x00" + bytes(color) * size) * size))
        + chunk(b"IEND", b"")
    )
    return b64encode(image).decode("ascii")


def update_json(path: Path, change) -> None:
    data = json.loads(path.read_text())
    change(data)
    path.write_text(json.dumps(data, ensure_ascii=False, indent="\t") + "\n")


async def populate(directory: Path) -> None:
    seed = upstream_root() / "test/fixtures/c3-loadable-minimal"
    shutil.copytree(seed, directory)
    (kind, metadata), *placements = DEMO_RECORDS
    if kind != "DEMO":
        raise ConstructError("Expected first demo record to define project settings")
    project = directory / "project.c3proj"
    layout = directory / f"layouts/{metadata['layout']}.json"

    def update_project(data):
        data.update(name=metadata["name"], viewportWidth=metadata["width"], viewportHeight=metadata["height"])
        data["properties"].update(
            name=metadata["name"], description="Two comparable blocks and a collectible token.",
            appId="dev.biome.construct3.demo",
        )
        [main_script] = data["rootFileFolders"]["script"]["items"]
        main_script.pop("file-info", None)
        main_script.update(name="biome-demo.js", **{"script-info": {"purpose": "main"}})

    def update_layout(data):
        data.update(width=metadata["width"], height=metadata["height"], eventSheet="MainSheet")
        data["layers"] = [layer for layer in data["layers"] if layer["name"] == metadata["layer"]]
        data["layers"][0].update(isTransparent=False, backgroundColor=metadata["background"], renderingMode="2d")

    update_json(project, update_project)
    update_json(layout, update_layout)
    (directory / "scripts/c3-runtime-bridge.js").unlink()
    main_script = files(__package__).joinpath("assets/demo-runtime.js").read_text(encoding="utf-8")
    (directory / "scripts/biome-demo.js").write_text(main_script)
    uids = {}
    created = set()
    async with connect(project) as client:
        for kind, item in placements:
            name = item["name"]
            if name not in created:
                await require_success(client, "create_object", name=name, pluginId={"SPRITE": "Sprite", "LABEL": "Text"}[kind])
                if kind == "SPRITE":
                    await require_success(
                        client, "replace_sprite_image", objectName=name,
                        animationName="Animation 1", frameIndex=0, pngBase64=png(item["color"]), width=16, height=16,
                    )
                created.add(name)
            plugin_args = {}
            if kind == "LABEL":
                plugin_args.update(originX=0, originY=0, properties={
                    "text": item["text"], "font": "Arial", "size": 20,
                    "color": [1, 1, 1, 1], "initially-visible": True,
                })
            result = await require_success(
                client, "add_instance_to_layout", layoutName=metadata["layout"], layerName=metadata["layer"],
                objectType=name, **{key: item[key] for key in ("x", "y", "width", "height")},
                tags=item["tag"], **plugin_args,
            )
            uids[item["tag"]] = result["generatedUid"]
    (directory / "scripts/biome-demo.js").write_text(
        f"const biomeDemoUIDs = Object.freeze({json.dumps(uids)});\n" + main_script,
        encoding="utf-8",
    )


async def require_success(client, tool, **args):
    result = await call(client, tool, **args)
    if result.get("success") is not True:
        raise ConstructError(f"Demo tool {tool} did not confirm a write")
    return result


async def generate(directory: Path) -> Path:
    directory = directory.resolve()
    if directory.exists():
        raise ConstructError(f"Choose a new demo folder, {directory} already exists")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as tmp:
        staged = Path(tmp) / "demo"
        await populate(staged)
        staged.rename(directory)
    return directory / "project.c3proj"


def pack(project: Path, archive: Path) -> None:
    """Zip the editor's folder files at archive root, excluding tool backups."""
    project = project.resolve()
    archive = archive.resolve()
    if not (project / "project.c3proj").is_file() or archive.is_relative_to(project) or archive.suffix != ".c3p":
        raise ConstructError("Use a demo folder and a new .c3p path outside the folder")
    with ZipFile(archive, "x", ZIP_DEFLATED) as output:
        output.write(project / "project.c3proj", "project.c3proj")
        for directory in ("eventSheets", "layouts", "objectTypes", "icons", "images", "scripts"):
            for path in sorted((project / directory).rglob("*")):
                if path.is_file() and not path.name.startswith(".") and ".bak" not in path.suffixes:
                    output.write(path, path.relative_to(project).as_posix())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    create = sub.add_parser("create", help="Create a new editable folder project")
    create.add_argument("folder", type=Path)
    archive = sub.add_parser("pack", help="Package the current folder as .c3p for Construct")
    archive.add_argument("folder", type=Path)
    archive.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "create":
            print(asyncio.run(generate(args.folder)))
        else:
            pack(args.folder, args.archive)
            print(args.archive.resolve())
    except (OSError, ConstructError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0
