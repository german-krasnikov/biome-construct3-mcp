"""Render Construct adapter registration from compiler-validated TOOL declarations."""

import argparse
import ast
import json
import os
import subprocess
import sys
from pathlib import Path
from pprint import pformat

DSL = Path(__file__).resolve().parent
ROOT = DSL.parent
CORE = ROOT.parent / "biome-game-engine-core-mcp"
SOURCE = DSL / "scene-tools.biome"
EXPECTATIONS = DSL / "scene-expectations.core-data"
TARGET = ROOT / "server/src/construct3_mcp/generated"
CLI = Path(os.environ.get("BIOME_DSL_ROOT", ROOT.parent / "biome-dsl")) / (
    "implementations/typescript/packages/biome/src/bin.mjs"
)

sys.path.insert(0, str(CORE / "dsl"))
from forward_codegen import render_forward_tools
from product_codegen import content_lock, emit, run_project

VOCABULARY = CORE / "src/biome_editor/public_names.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", choices=("check",))
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--native", action="store_true", help=argparse.SUPPRESS)
    options = parser.parse_args()
    check = options.check or options.mode == "check"
    if not options.native:
        return run_project(
            DSL, check=check, source=SOURCE, default_source=SOURCE,
            router=TARGET, default_router=TARGET, native_args=[],
        )
    node = os.environ.get("BIOME_NODE", "node")
    records = json.loads(subprocess.check_output([node, str(CLI), "read", str(EXPECTATIONS), "--format", "json"]))
    expected = {record["value"]["id"]: record["value"] for record in records}
    if not all(record["tag"] == "TOOL" for record in records) or len(expected) != len(records):
        raise ValueError("Invalid or duplicate TOOL expectations")
    tool_module = render_forward_tools(SOURCE)
    specs = next(
        ast.literal_eval(statement.value) for statement in ast.parse(tool_module).body
        if isinstance(statement, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "TOOL_SPECS" for target in statement.targets)
    )
    doc = ["# Construct 3 tool catalog", "", "| Command | Effect | Purpose |", "| --- | --- | --- |"]
    for name, spec in specs.items():
        args = [
            {"name": key, **{attr: value for attr, value in detail.items() if attr != "required"}}
            for key, detail in spec["args"].items()
        ]
        effect, summary = spec["effect"], spec["summary"]
        if expected.pop(name, None) != {"id": name, "effect": effect, "args": args}:
            raise ValueError(f"Catalog expectation differs for {name}")
        doc.append(f"| `{name}({', '.join(spec['args'])})` | {effect} | {summary} |")
    if expected:
        raise ValueError(f"Unused expectations: {sorted(expected)}")
    if specs.keys() != json.loads(VOCABULARY.read_text())["construct3"].keys():
        raise ValueError("Construct 3 tool names differ from the shared vocabulary")
    policy_source = DSL / "adapter.core-data"
    [record] = json.loads(subprocess.check_output([node, str(CLI), "read", str(policy_source), "--format", "json"]))
    if record["tag"] != "ADAPTER":
        raise ValueError("Expected Construct ADAPTER policy")
    policy = record["value"]
    demo_source = DSL / "demo.core-data"
    demo = json.loads(subprocess.check_output([node, str(CLI), "read", str(demo_source), "--format", "json"]))
    outputs = {
        TARGET / "demo.py": "# Generated from demo.core-data. Do not edit.\n\nDEMO_RECORDS = " + pformat(
            [(row["tag"], row["value"]) for row in demo], sort_dicts=False
        ) + "\n",
        TARGET / "policy.py": "# Generated from adapter.core-data. Do not edit.\n\n" + "".join(
            f"{key.upper()} = {value!r}\n" for key, value in policy.items()
        ),
        TARGET / "tools.py": tool_module,
        ROOT / "docs/tools.md": "\n".join(doc) + "\n",
    }
    if not emit(outputs, check=check):
        return 1
    lock = content_lock(
        ROOT, [SOURCE, EXPECTATIONS, policy_source, demo_source, DSL / "project.lock",
               DSL / "biome.project", Path(__file__).resolve()], list(outputs),
    )
    return int(not emit({DSL / "content-lock.json": lock}, check=check))


if __name__ == "__main__":
    sys.exit(main())
