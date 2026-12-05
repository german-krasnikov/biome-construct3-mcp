"""Installed Construct scene guide."""

from importlib.resources import files

from biome_mcp.mcp.skills import BatchSkill

BATCH_SKILL = BatchSkill(
    "construct3-scene",
    "Read and edit a Construct 3 folder project using stable instance addresses.",
    files(__package__).joinpath("batch-guide.md").read_text(encoding="utf-8"),
)
