"""Predefined tools: registered WorkspaceSpecs shipped with the application.

They use the exact same contract and validator as templates and AI-generated workspaces. Loading
fails fast if a shipped spec is structurally invalid; being loadable does not make it executable.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from matchbraid.registries import Registry
from matchbraid.workspaces.spec import WorkspaceSpec
from matchbraid.workspaces.validation import validate_workspace

PREDEFINED_DIR = Path(__file__).resolve().parent / "predefined_tools"


@dataclass(frozen=True)
class PredefinedTool:
    tool_id: str
    spec: WorkspaceSpec


def load_predefined_tools(registry: Registry) -> dict[str, PredefinedTool]:
    tools: dict[str, PredefinedTool] = {}
    for path in sorted(PREDEFINED_DIR.glob("*.json")):
        validation, spec = validate_workspace(json.loads(path.read_text(encoding="utf-8")), registry)
        if validation.status == "invalid" or spec is None:
            raise RuntimeError(f"Predefined tool {path.stem} is not a valid WorkspaceSpec")
        if spec.workspace.origin.kind != "predefined_tool":
            raise RuntimeError(f"Predefined tool {path.stem} must declare a predefined_tool origin")
        tools[path.stem] = PredefinedTool(tool_id=path.stem, spec=spec)
    return tools
