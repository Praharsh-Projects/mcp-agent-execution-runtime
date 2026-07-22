from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class SkillDefinition:
    name: str
    description: str
    capability: str
    risk_level: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class SkillRegistry:
    def __init__(self) -> None:
        self._skills: dict[str, SkillDefinition] = {}

    def register(self, skill: SkillDefinition) -> None:
        if skill.name in self._skills:
            raise ValueError(f"Skill {skill.name!r} is already registered")
        self._skills[skill.name] = skill

    def get(self, name: str) -> SkillDefinition:
        try:
            return self._skills[name]
        except KeyError as exc:
            raise ValueError(f"Unknown skill: {name}") from exc

    def list(self) -> list[dict[str, Any]]:
        return [self._skills[name].to_dict() for name in sorted(self._skills)]


def default_skill_registry() -> SkillRegistry:
    registry = SkillRegistry()
    registry.register(
        SkillDefinition(
            name="bounded-calculation",
            description="Evaluate one expression through the bounded Python execution policy.",
            capability="bounded_python",
            risk_level="restricted",
        )
    )
    registry.register(
        SkillDefinition(
            name="session-recall",
            description="Read a bounded, redacted context window for the current session namespace.",
            capability="memory_lookup",
            risk_level="low",
        )
    )
    registry.register(
        SkillDefinition(
            name="document-request",
            description="Record a request without invoking an execution capability.",
            capability="document",
            risk_level="low",
        )
    )
    registry.register(
        SkillDefinition(
            name="sdlc-change-review",
            description="Build bounded change context, identify risk, map tests, and draft review documentation.",
            capability="sdlc_review",
            risk_level="moderate",
        )
    )
    return registry
