"""Threshold rules: 'alert when <stat> <operator> <value> for <side>'."""
from __future__ import annotations

import operator
from collections.abc import Callable
from enum import Enum
from pathlib import Path

import yaml
from pydantic import BaseModel, field_validator

from match_alerts.models import Alert, MatchSnapshot, TeamStats

OPERATORS: dict[str, Callable[[float, float], bool]] = {
    ">": operator.gt,
    ">=": operator.ge,
    "<": operator.lt,
    "<=": operator.le,
    "==": operator.eq,
}


class Side(str, Enum):
    HOME = "home"
    AWAY = "away"
    EITHER = "either"


class ThresholdRule(BaseModel):
    name: str
    stat: str
    operator: str
    value: float
    side: Side = Side.EITHER
    min_minute: int = 0
    message: str = "{team}: {stat} is {value} at minute {minute}"

    @field_validator("operator")
    @classmethod
    def _known_operator(cls, op: str) -> str:
        if op not in OPERATORS:
            raise ValueError(f"Unknown operator {op!r}; use one of {list(OPERATORS)}")
        return op

    @field_validator("stat")
    @classmethod
    def _known_stat(cls, stat: str) -> str:
        if stat not in TeamStats.model_fields or stat == "name":
            raise ValueError(f"Unknown stat {stat!r}; use a numeric field of TeamStats")
        return stat

    def evaluate(self, snapshot: MatchSnapshot) -> list[Alert]:
        """Return an alert for each team in `snapshot` that meets this rule."""
        if snapshot.minute < self.min_minute:
            return []

        teams: list[TeamStats] = []
        if self.side in (Side.HOME, Side.EITHER):
            teams.append(snapshot.home)
        if self.side in (Side.AWAY, Side.EITHER):
            teams.append(snapshot.away)

        compare = OPERATORS[self.operator]
        alerts = []
        for team in teams:
            actual = getattr(team, self.stat)
            if compare(actual, self.value):
                alerts.append(
                    Alert(
                        rule_name=self.name,
                        match_id=snapshot.match_id,
                        team=team.name,
                        minute=snapshot.minute,
                        message=self.message.format(
                            team=team.name, stat=self.stat, value=actual, minute=snapshot.minute
                        ),
                    )
                )
        return alerts


def load_rules(path: str | Path) -> list[ThresholdRule]:
    """Load and validate rules from a YAML file (fails fast on a typo)."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return [ThresholdRule(**raw) for raw in data.get("rules", [])]
