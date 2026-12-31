"""What the people of this house said about the pictures. Only numbers are kept, no pictures.

The model itself never changes. Every camera learns two things of its own: which things at which
place are taken for a person, and how sure a person has to be. Somebody who is clearly a person is
always told, whatever was learned.
"""

from __future__ import annotations

import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    DOMAIN,
    LESSONS_LEAST,
    LESSONS_MOST,
    MAYBE,
    PERSON,
    SURE,
    SURE_STEPS,
    THING_MARGIN,
)

FIRST_VIEW = ""


def same(one: dict[str, Any], other: dict[str, Any], kinds: bool = True) -> bool:
    """Return whether two finds are at the same place and as large, and of the same kind."""
    a, b = one["box"], other["box"]
    wide = min(a[2], b[2]) - max(a[0], b[0])
    high = min(a[3], b[3]) - max(a[1], b[1])
    if kinds and one["kind"] != other["kind"] or wide <= 0 or high <= 0:
        return False
    common = wide * high
    return common / (sum((c[2] - c[0]) * (c[3] - c[1]) for c in (a, b)) - common) > 0.5


class Lessons:
    """The answers to "what was it?", for the cameras of one recorder."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.lessons.{entry_id}")
        self._lessons: list[dict[str, Any]] = []
        self._views: dict[str, str] = {}  # channel -> where the camera looks
        self._sure: dict[int, float] = {}

    async def load(self) -> None:
        """Read what was learned."""
        kept = await self._store.async_load() or {}
        self._lessons, self._views = kept.get("lessons", []), kept.get("views", {})

    async def forget(self) -> None:
        """Remove everything, together with the recorder."""
        await self._store.async_remove()

    async def _keep(self) -> None:
        self._sure.clear()
        await self._store.async_save({"lessons": self._lessons, "views": self._views})

    def view(self, channel: int) -> str:
        """Return where the camera looks: the name of a saved position, or something unique."""
        return self._views.get(str(channel), FIRST_VIEW)

    async def turned(self, channel: int, name: str | None) -> None:
        """The camera looks elsewhere, at a saved position or anywhere: other things are there."""
        self._views[str(channel)] = name or f"?{time.time():.0f}"
        await self._keep()

    async def named(self, channel: int, name: str) -> None:
        """Where the camera looks now was saved under this name."""
        before = self.view(channel)
        self._lessons = [
            lesson for lesson in self._lessons
            if lesson["channel"] != channel or lesson["view"] != name or name == before
        ]  # fmt: skip
        for lesson in self._lessons:
            if lesson["channel"] == channel and lesson["view"] == before:
                lesson["view"] = name
        self._views[str(channel)] = name
        await self._keep()

    def what(self, picture: str) -> str | None:
        """Return what was said about a picture."""
        return next((e["what"] for e in self._lessons if e["id"] == picture), None)

    async def tell(self, picture: dict[str, Any], what: str | None) -> None:
        """Remember what is on a picture; None takes it back."""
        self._lessons = [lesson for lesson in self._lessons if lesson["id"] != picture["id"]]
        if what:
            keep = ("id", "channel", "view", "find", "hint")
            self._lessons.append({**{key: picture[key] for key in keep}, "what": what})
            mine = [e for e in self._lessons if e["channel"] == picture["channel"]]
            for old in mine[:-LESSONS_MOST]:
                self._lessons.remove(old)
        await self._keep()

    def _of(self, channel: int) -> list[dict[str, Any]]:
        return [lesson for lesson in self._lessons if lesson["channel"] == channel]

    def sure(self, channel: int) -> float:
        """Return how sure a person has to be on this camera."""
        if channel not in self._sure:
            self._sure[channel] = self._weigh(channel)
        return self._sure[channel]

    def maybe(self, channel: int) -> float:
        """Return how sure somebody has to be who is seen to move."""
        return round(self.sure(channel) - SURE[PERSON] + MAYBE, 3)

    def _weigh(self, channel: int) -> float:
        """Find the limit that would have been right most often; to miss a person is worse."""
        people, others = [], []
        for lesson in self._of(channel):
            seen = next(
                (f for f in (lesson["find"], lesson["hint"]) if f and f["kind"] == PERSON), None
            )
            if seen:
                (people if lesson["what"] == PERSON else others).append(seen["score"])
        usual = SURE[PERSON]
        if len(people) + len(others) < LESSONS_LEAST:
            return usual

        def cost(limit: float) -> float:
            missed = sum(score < limit for score in people)
            wrong = sum(score >= limit for score in others)
            return 3 * missed + wrong + 20 * abs(limit - usual)

        return min(SURE_STEPS, key=lambda limit: (round(cost(limit), 6), limit))

    def thing(self, channel: int, find: dict[str, Any]) -> bool:
        """Return whether this was said to be something else, at this place and about as sure."""
        view = self.view(channel)
        here = [lesson for lesson in self._of(channel) if lesson["view"] == view]
        if any(
            lesson["what"] == PERSON and lesson["find"] and same(lesson["find"], find, kinds=False)
            for lesson in here
        ):
            return False
        return any(
            (old := lesson["find"] or lesson["hint"])
            and lesson["what"] not in (PERSON, find["kind"])
            and find["score"] <= old["score"] + THING_MARGIN
            and same(old, find)
            for lesson in here
        )

    def summary(self) -> dict[str, dict[str, Any]]:
        """Return what was learned, for the diagnostics."""
        return {
            str(channel + 1): {"answers": len(self._of(channel)), "sure": self.sure(channel)}
            for channel in sorted({lesson["channel"] for lesson in self._lessons})
        }
