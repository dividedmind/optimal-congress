"""Test that the browser app in `docs/` decides the same way as the CLI."""

import json
import random
import re
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

import pytest

from optimal_congress.decide import Duel, Preferences, find_next
from optimal_congress.schema import Comparison, Event, Rating

PAGE = Path(__file__).parents[3] / "docs" / "index.html"
DAY = datetime(2026, 12, 28, tzinfo=timezone.utc)

RUN_CASES = """
const cases = JSON.parse(require("fs").readFileSync(0, "utf8"));
console.log(JSON.stringify(cases.map(({ events, comparisons, rejected }) => {
  const step = findNext(events, new Preferences(comparisons, rejected));
  if (!step) return null;
  if (step.event) return [step.event.id];
  return [step.favourite.id, step.rival.id, step.open];
})));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="requires node")
def test_web_app_matches_cli() -> None:
    """Compare every step of random sessions."""
    cases: list[dict] = []
    expected: list[list | None] = []
    for seed in range(10):
        rng = random.Random(seed)
        events: set[Event] = set()
        for number in range(40):
            start = DAY + timedelta(minutes=15 * rng.randrange(60))
            events.add(
                Event(
                    id=UUID(int=rng.getrandbits(128)),
                    name="",
                    slug=f"event-{number}",
                    track=None,
                    assembly="",
                    room=None,
                    schedule_start=start,
                    schedule_end=start + timedelta(minutes=15 * rng.randrange(9)),
                )
            )
        comparisons: list[Comparison] = []
        ratings: list[Rating] = []
        while True:
            step = find_next(events, Preferences(comparisons, ratings))
            cases.append(
                {
                    "events": [
                        {
                            "id": str(event.id),
                            "start": event.schedule_start.timestamp(),
                            "end": event.schedule_end.timestamp(),
                        }
                        for event in events
                    ],
                    "comparisons": [
                        {"winner": str(c.winner_id), "loser": str(c.loser_id)}
                        for c in comparisons
                    ],
                    "rejected": [str(rating.event_id) for rating in ratings],
                }
            )
            if step is None:
                expected.append(None)
                break
            if isinstance(step, Duel):
                pair = [step.favourite.id, step.rival.id]
                expected.append([*map(str, pair), step.open_rivals])
                rng.shuffle(pair)
                if rng.random() < 0.1:
                    ratings += [Rating(event_id=id_, score=0) for id_ in pair]
                else:
                    comparisons.append(Comparison(winner_id=pair[0], loser_id=pair[1]))
            else:
                expected.append([str(step.id)])
                ratings.append(Rating(event_id=step.id, score=0))

    match = re.search(r'<script id="logic">(.*?)</script>', PAGE.read_text(), re.S)
    assert match is not None
    result = subprocess.run(
        ["node", "-e", match.group(1) + RUN_CASES],
        input=json.dumps(cases),
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(result.stdout) == expected
