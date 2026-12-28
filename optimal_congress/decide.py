"""Decide where to go next, by comparing pairs of conflicting events.

The schedule built here is 'stable': whenever an event is skipped, that is because of
an overlapping scheduled event that the user prefers. Such a schedule only depends on
preferences between overlapping events, and can be resolved chronologically. So the
user is only asked for the comparisons that are needed to settle the next event.
"""

import os
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from optimal_congress.io.cache import (
    delete_comparison,
    delete_rating,
    save_comparison,
    save_rating,
)
from optimal_congress.schema import Comparison, Event, Rating, Room, events_overlap

MAX_DESCRIPTION_LENGTH = 500


class Preferences:
    """What is known about the user's preferences between events."""

    def __init__(self, comparisons: list[Comparison], ratings: list[Rating]) -> None:
        """Index comparisons and the latest rating of each event."""
        self._losers: dict[UUID, set[UUID]] = defaultdict(set)
        for comparison in comparisons:
            self._losers[comparison.winner_id].add(comparison.loser_id)
        self._scores = {
            rating.event_id: rating.score
            for rating in sorted(ratings, key=lambda rating: rating.timestamp)
        }

    def is_rejected(self, event_id: UUID) -> bool:
        """Check if the user is not interested in an event, i.e. rated it 0."""
        return self._scores.get(event_id) == 0

    def prefers(self, event_id: UUID, other_id: UUID) -> bool | None:
        """Check if an event is preferred over another one.

        Comparisons are transitive, and take precedence over ratings.

        Returns:
            Whether the first event is preferred, or None if this is not known.
        """
        if self._beats(event_id, other_id):
            return True
        if self._beats(other_id, event_id):
            return False
        score, other_score = self._scores.get(event_id), self._scores.get(other_id)
        if score is None or other_score is None or score == other_score:
            return None
        return score > other_score

    def _beats(self, winner_id: UUID, loser_id: UUID) -> bool:
        """Check if a chain of comparisons leads from winner to loser."""
        seen = {winner_id}
        stack = [winner_id]
        while stack:
            for event_id in self._losers.get(stack.pop(), ()):
                if event_id == loser_id:
                    return True
                if event_id not in seen:
                    seen.add(event_id)
                    stack.append(event_id)
        return False


@dataclass(frozen=True)
class Duel:
    """A comparison that the user has to make, before the next event is settled."""

    favourite: Event
    rival: Event
    open_rivals: int  # number of rivals not yet compared to the current favourite


def find_next(events: set[Event], preferences: Preferences) -> Event | Duel | None:
    """Find the first event of the user's schedule.

    Args:
        events: Events the user could still attend.
        preferences: Known preferences of the user.
    Returns:
        The event to attend next, or the comparison needed to make progress on
        finding it, or None if there is nothing to attend.
    """
    pool = sorted(
        (event for event in events if not preferences.is_rejected(event.id)),
        key=lambda event: (event.schedule_start, event.schedule_end, str(event.id)),
    )
    settled: Event | None = None
    while pool:
        # find an event that is preferred over all events it overlaps with
        favourite = pool[0]
        beaten: set[UUID] = set()  # guarantees termination on circular preferences
        while True:
            open_rivals: list[Event] = []
            better: Event | None = None
            for rival in pool:
                if (
                    rival == favourite
                    or rival.id in beaten
                    or not events_overlap(favourite, rival)
                ):
                    continue
                preferred = preferences.prefers(favourite.id, rival.id)
                if preferred is None:
                    open_rivals.append(rival)
                elif not preferred:
                    better = rival
                    break
            if better is not None:
                beaten.add(favourite.id)
                favourite = better
            elif open_rivals:
                return Duel(favourite, open_rivals[0], len(open_rivals))
            else:
                break
        # it will be attended, but there may be time for something else before
        settled = favourite
        pool = [
            event
            for event in pool
            if event != favourite and event.schedule_end <= favourite.schedule_start
        ]
    return settled


def filter_attendable_events(
    events: set[Event], now: datetime, free_from: datetime
) -> set[Event]:
    """Return events that have not started yet, and start once the user is free."""
    return {
        event
        for event in events
        if event.schedule_start > now and event.schedule_start >= free_from
    }


def enquire_next_events(
    events: set[Event],
    rooms: set[Room],
    ratings: set[Rating],
    comparisons: set[Comparison],
    free_from: datetime,
    get_now: Callable[[], datetime],
) -> list[Event]:
    """Ask for comparisons until the user knows where to go, and save the answers.

    Args:
        events: Events to choose from.
        rooms: Rooms of the events.
        ratings: Previous ratings.
        comparisons: Previous comparisons.
        free_from: Time from which on the user can attend events.
        get_now: Returns the current time. Events that started are skipped.
    Returns:
        The events to attend, in chronological order.
    """
    room_names = {room.id: room.name for room in rooms}
    all_ratings = list(ratings)
    all_comparisons = list(comparisons)
    plan: list[Event] = []
    # answers of this session, together with the plan before the answer
    history: list[tuple[list[Comparison | Rating], list[Event]]] = []

    def record(*answers: Comparison | Rating) -> None:
        for answer in answers:
            if isinstance(answer, Rating):
                save_rating(answer)
                all_ratings.append(answer)
            else:
                save_comparison(answer)
                all_comparisons.append(answer)
        history.append((list(answers), list(plan)))

    def undo() -> None:
        if not history:
            return
        answers, plan_before = history.pop()
        for answer in answers:
            if isinstance(answer, Rating):
                delete_rating(answer)
                all_ratings.remove(answer)
            else:
                delete_comparison(answer)
                all_comparisons.remove(answer)
        plan[:] = plan_before

    while True:
        step = find_next(
            events=filter_attendable_events(
                events=events - set(plan),
                now=get_now(),
                free_from=plan[-1].schedule_end if plan else free_from,
            ),
            preferences=Preferences(all_comparisons, all_ratings),
        )
        if step is None:
            print("\nNo further upcoming events to choose from.")
            break

        os.system("cls" if os.name == "nt" else "clear")
        if isinstance(step, Duel):
            left, right = step.favourite, step.rival
            print(f"\nWhich one do you prefer? ({step.open_rivals} left to compare)")
            print(f"\n[1] {describe_event(left, room_names)}")
            print(f"\n[2] {describe_event(right, room_names)}")
            answer = _ask(
                "\n1/2: prefer, 0: not interested in either, u: undo, Enter: exit > ",
                {"1", "2", "0", "u", ""},
            )
            if answer == "1":
                record(Comparison(winner_id=left.id, loser_id=right.id))
            elif answer == "2":
                record(Comparison(winner_id=right.id, loser_id=left.id))
            elif answer == "0":
                record(
                    Rating(event_id=left.id, score=0),
                    Rating(event_id=right.id, score=0),
                )
            elif answer == "u":
                undo()
            else:
                print("\nNot settled yet, your favourite so far:")
                print(format_event_line(left, room_names))
                break
        else:
            print(f"\nGo here next:\n\n{describe_event(step, room_names)}")
            answer = _ask(
                "\np: plan what comes after, 0: not interested, u: undo, "
                "Enter: exit > ",
                {"p", "0", "u", ""},
            )
            if answer == "p":
                plan.append(step)
            elif answer == "0":
                record(Rating(event_id=step.id, score=0))
            elif answer == "u":
                undo()
            else:
                plan.append(step)
                break

    if plan:
        print("\nYour plan:")
        for event in plan:
            print(format_event_line(event, room_names))
    return plan


def _ask(prompt: str, valid_answers: set[str]) -> str:
    """Ask until a valid answer is given. Interrupting counts as empty answer."""
    while True:
        try:
            answer = input(prompt).strip().lower()
        except (KeyboardInterrupt, EOFError):
            print()
            return ""
        if answer in valid_answers:
            return answer


def _format_time(event: Event) -> str:
    """Return start and end time of an event."""
    start = event.schedule_start.strftime("%a %d %H:%M")
    end = event.schedule_end.strftime("%H:%M")
    return f"{start}-{end}"


def _get_room_name(event: Event, room_names: dict[UUID, str]) -> str:
    """Return the room name of an event, or an empty string if it is not known."""
    return room_names.get(event.room, "") if event.room else ""


def format_event_line(event: Event, room_names: dict[UUID, str]) -> str:
    """Return a one-line summary of an event."""
    assembly = f"({event.assembly})" if event.assembly else ""
    parts = [_format_time(event), _get_room_name(event, room_names), assembly]
    place_and_time = " ".join(part for part in parts if part)
    return f"- {place_and_time}: {event.name} ({event.url})"


def describe_event(event: Event, room_names: dict[UUID, str]) -> str:
    """Return a detailed, multi-line description of an event."""
    description = event.description.strip()
    if len(description) > MAX_DESCRIPTION_LENGTH:
        description = description[:MAX_DESCRIPTION_LENGTH].rstrip() + "..."
    languages = f" ({', '.join(event.language)})" if event.language else ""
    parts = [
        f"{event.name}{languages}",
        _format_time(event),
        f"Room: {_get_room_name(event, room_names) or 'not specified'}",
        f"Assembly: {event.assembly or 'not specified'}",
        description,
        event.url,
    ]
    return "\n".join(part for part in parts if part)
