"""Test deciding on next events by pairwise comparison."""

import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

import pytest
import typer

from optimal_congress.cli import (
    TZ_CONGRESS,
    filter_events_by_assemblies,
    resolve_free_from,
)
from optimal_congress.decide import (
    Duel,
    Preferences,
    describe_event,
    enquire_next_events,
    filter_attendable_events,
    find_next,
    format_event_line,
)
from optimal_congress.io import cache
from optimal_congress.schema import Comparison, Event, Rating, events_overlap

DAY = datetime(2026, 12, 28, tzinfo=timezone.utc)


def make_event(number: int, start: float, end: float) -> Event:
    """Create event, with start and end given in hours."""
    return Event(
        id=UUID(int=number),
        name=f"event {number}",
        slug=f"event-{number}",
        track=None,
        assembly="",
        room=None,
        schedule_start=DAY + timedelta(hours=start),
        schedule_end=DAY + timedelta(hours=end),
    )


def prefer(*events: Event) -> list[Comparison]:
    """Create comparisons for events in descending order of preference."""
    return [
        Comparison(winner_id=winner.id, loser_id=loser.id)
        for winner, loser in zip(events, events[1:])
    ]


A = make_event(1, 10, 11)
B = make_event(2, 10.5, 12)
C = make_event(3, 11.5, 13)


@pytest.fixture(autouse=True)
def cache_dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the user's cache untouched."""
    monkeypatch.setattr(cache, "DIR_RATINGS_CACHE", tmp_path / "ratings")
    monkeypatch.setattr(cache, "DIR_COMPARISONS_CACHE", tmp_path / "comparisons")


def run(
    monkeypatch: pytest.MonkeyPatch, events: set[Event], answers: list[str]
) -> list[Event]:
    """Run the interactive session with given answers, starting from the cache."""
    remaining = iter(answers)
    monkeypatch.setattr("builtins.input", lambda _: next(remaining))
    monkeypatch.setattr("os.system", lambda _: 0)
    plan = enquire_next_events(
        events=events,
        rooms=set(),
        ratings=cache.load_ratings(exit_if_empty=False),
        comparisons=cache.load_comparisons(),
        free_from=DAY,
        get_now=lambda: DAY,
    )
    assert list(remaining) == []
    return plan


def test_preferences_transitive_and_ratings() -> None:
    ratings = [
        Rating(event_id=A.id, score=1),
        Rating(event_id=C.id, score=9),
    ]
    assert Preferences([], []).prefers(A.id, C.id) is None
    assert Preferences([], ratings).prefers(A.id, C.id) is False
    # comparisons take precedence over ratings
    assert Preferences(prefer(A, B, C), ratings).prefers(A.id, C.id) is True
    assert Preferences(prefer(A, B, C), ratings).prefers(C.id, A.id) is False


def test_find_next_without_conflict() -> None:
    assert find_next(set(), Preferences([], [])) is None
    assert find_next({A, C}, Preferences([], [])) == A


def test_find_next_asks_only_about_conflicts() -> None:
    assert find_next({A, B, C}, Preferences([], [])) == Duel(A, B, 1)
    assert find_next({A, B, C}, Preferences(prefer(A, B), [])) == A
    # B is only attended if it also wins against C
    assert find_next({A, B, C}, Preferences(prefer(B, A), [])) == Duel(B, C, 1)
    assert find_next({A, B, C}, Preferences(prefer(B, A) + prefer(B, C), [])) == B
    # B loses against C, which leaves time for A
    assert find_next({A, B, C}, Preferences(prefer(C, B, A), [])) == A


def test_find_next_skips_rejected() -> None:
    ratings = [Rating(event_id=A.id, score=0)]
    assert find_next({A, C}, Preferences([], ratings)) == C


def test_find_next_terminates_on_circular_preferences() -> None:
    events = [make_event(i, 10, 11) for i in range(1, 4)]
    circular = prefer(*events, events[0])
    assert find_next(set(events), Preferences(circular, [])) in events


def test_find_next_terminates_on_events_without_duration() -> None:
    assert find_next({make_event(1, 10, 10)}, Preferences([], [])) is not None


@pytest.mark.parametrize("seed", range(20))
def test_schedule_equals_greedy_by_preference(seed: int) -> None:
    """Resolving chronologically matches picking favourites first."""
    rng = random.Random(seed)
    events = []
    for number in range(40):
        start = rng.randrange(0, 80) / 4
        events.append(make_event(number, start, start + rng.randrange(1, 12) / 4))
    rank = {event.id: rng.random() for event in events}

    expected: set[Event] = set()
    for event in sorted(events, key=lambda event: rank[event.id], reverse=True):
        if not any(events_overlap(event, other) for other in expected):
            expected.add(event)

    comparisons: list[Comparison] = []
    schedule: list[Event] = []
    free_from = DAY
    while True:
        step = find_next(
            {event for event in events if event.schedule_start >= free_from},
            Preferences(comparisons, []),
        )
        if step is None:
            break
        if isinstance(step, Duel):
            pair = sorted([step.favourite, step.rival], key=lambda e: -rank[e.id])
            comparisons += prefer(*pair)
        else:
            schedule.append(step)
            free_from = step.schedule_end
    assert set(schedule) == expected
    assert len(schedule) == len(expected)


def test_filter_attendable_events() -> None:
    # A has just started
    now = A.schedule_start
    assert filter_attendable_events({A, B, C}, now, now) == {B, C}
    # C starts exactly when the user is free
    assert filter_attendable_events({A, B, C}, now, C.schedule_start) == {C}


def test_session_plans_ahead_and_remembers(monkeypatch: pytest.MonkeyPatch) -> None:
    assert run(monkeypatch, {A, B, C}, ["1", "p", ""]) == [A, C]
    # nothing is asked again
    assert run(monkeypatch, {A, B, C}, [""]) == [A]


def test_session_exit_during_comparison(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(monkeypatch, {A, B, C}, ["2", ""]) == []
    assert "favourite so far:\n- Mon 28 10:30-12:00: event 2" in capsys.readouterr().out


def test_session_reject_and_undo(monkeypatch: pytest.MonkeyPatch) -> None:
    # invalid input is asked again, and undo restores both rejected events
    assert run(monkeypatch, {A, B, C}, ["foo", "0", "u", "u", "2", "u", "0", ""]) == [C]
    assert cache.load_comparisons() == set()
    ratings = cache.load_ratings(exit_if_empty=False)
    assert {rating.event_id for rating in ratings} == {A.id, B.id}


def test_session_undo_restores_plan(monkeypatch: pytest.MonkeyPatch) -> None:
    # the undone comparison was made before A was planned
    assert run(monkeypatch, {A, B}, ["1", "u", "2", ""]) == [B]
    assert len(cache.load_comparisons()) == 1


def test_event_overview_shows_room_and_assembly() -> None:
    room_id = UUID(int=99)
    event = A.model_copy(update={"assembly": "ccc", "room": room_id})
    room_names = {room_id: "Saal 1"}
    assert "\nRoom: Saal 1\nAssembly: ccc\n" in describe_event(event, room_names)
    assert "10:00-11:00 Saal 1 (ccc): event 1" in format_event_line(event, room_names)
    # neither is known
    assert "\nRoom: not specified\nAssembly: not specified\n" in describe_event(A, {})


def test_filter_events_by_assemblies() -> None:
    ccc = A.model_copy(update={"assembly": "ccc"})
    sos = B.model_copy(update={"assembly": "sos"})
    assert filter_events_by_assemblies({ccc, sos, C}, ["ccc", "sos"]) == {ccc, sos}
    with pytest.raises(typer.BadParameter):
        filter_events_by_assemblies({ccc, sos}, ["foo"])


def test_resolve_free_from() -> None:
    now = datetime(2026, 12, 28, 23, 30, 15, tzinfo=TZ_CONGRESS)

    def resolve(text: str, fmt: str = "%H:%M") -> datetime:
        return resolve_free_from(datetime.strptime(text, fmt), now)

    assert resolve_free_from(None, now) == now
    assert resolve("23:45") == datetime(2026, 12, 28, 23, 45, tzinfo=TZ_CONGRESS)
    assert resolve("23:30") == datetime(2026, 12, 28, 23, 30, tzinfo=TZ_CONGRESS)
    assert resolve("00:15") == datetime(2026, 12, 29, 0, 15, tzinfo=TZ_CONGRESS)
    assert resolve("2026-12-30 10:00", "%Y-%m-%d %H:%M") == datetime(
        2026, 12, 30, 10, tzinfo=TZ_CONGRESS
    )
