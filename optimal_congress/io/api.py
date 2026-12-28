"""Functions for read operations against congress API."""

from datetime import datetime
from uuid import UUID

import requests

from optimal_congress.config import API_EVENTS, API_ROOMS, API_SCHEDULE
from optimal_congress.schema import Event, Room


def _load_events_from_schedule(schedule_dict: dict) -> set[Event]:
    """Parse events from schedule dictionary."""
    schedule = schedule_dict.get("schedule", {})
    events_raw = schedule.get("events", [])
    events: set[Event] = set()
    for e in events_raw:
        room_obj = e.get("room")
        room_id = (
            UUID(room_obj["guid"])
            if isinstance(room_obj, dict) and room_obj.get("guid")
            else (UUID(room_obj) if isinstance(room_obj, str) else None)
        )
        track_obj = e.get("track")
        track_name = (
            track_obj.get("slug")
            if isinstance(track_obj, dict)
            else (track_obj if isinstance(track_obj, str) else None)
        )
        assembly_name = (e.get("meta") or {}).get("assembly") or e.get("assembly") or ""
        start_str = e.get("start") or e.get("schedule_start")
        end_str = e.get("end") or e.get("schedule_end")
        if not start_str or not end_str:
            continue
        events.add(
            Event(
                id=UUID(e["guid"]) if "guid" in e else UUID(e["id"]),
                name=e.get("title") or e.get("name"),
                slug=e["slug"],
                track=track_name,
                assembly=assembly_name,
                room=room_id,
                language=e.get("languages") or e.get("language"),
                description=e.get("description") or e.get("abstract") or "",
                schedule_start=datetime.fromisoformat(start_str),
                schedule_end=datetime.fromisoformat(end_str),
            )
        )
    return events


def _load_rooms_from_schedule(schedule_dict: dict) -> set[Room]:
    """Parse rooms from schedule dictionary."""
    schedule = schedule_dict.get("schedule", {})
    rooms: set[Room] = set()
    for r in schedule.get("conference", {}).get("rooms", []):
        parent = r.get("parent") or {}
        assembly = parent.get("name") or parent.get("slug") or ""
        rooms.add(
            Room(
                id=UUID(r["guid"]) if "guid" in r else UUID(r["id"]),
                name=r["name"],
                assembly=assembly,
            )
        )
    for e in schedule.get("events", []):
        r_obj = e.get("room")
        if isinstance(r_obj, dict) and r_obj.get("guid"):
            room_id = UUID(r_obj["guid"])
            if room_id not in {room.id for room in rooms}:
                assembly = (e.get("meta") or {}).get("assembly") or ""
                name = r_obj.get("name") or ""
                rooms.add(Room(id=room_id, name=name, assembly=assembly))
    return rooms


def fetch_events() -> set[Event]:
    """Load events from the API."""
    try:
        response = requests.get(url=API_EVENTS)
        if response.status_code == 200:
            events_dict = response.json()
            if isinstance(events_dict, list):
                events = {Event(**event) for event in events_dict}
                if len(events) > 0:
                    return events
    except Exception:
        pass

    # Fallback to schedule endpoint (e.g. 40C3 schedule.v2.json)
    response = requests.get(url=API_SCHEDULE)
    response.raise_for_status()
    events = _load_events_from_schedule(schedule_dict=response.json())
    if len(events) == 0:
        raise ValueError("No events found! Check state of congress API.")
    return events


def fetch_rooms() -> set[Room]:
    """Load rooms from the API."""
    try:
        response = requests.get(url=API_ROOMS)
        if response.status_code == 200:
            rooms_dict = response.json()
            if isinstance(rooms_dict, list):
                rooms = {Room(**room) for room in rooms_dict}
                if len(rooms) > 0:
                    return rooms
    except Exception:
        pass

    # Fallback to schedule endpoint (e.g. 40C3 schedule.v2.json)
    response = requests.get(url=API_SCHEDULE)
    response.raise_for_status()
    rooms = _load_rooms_from_schedule(schedule_dict=response.json())
    if len(rooms) == 0:
        raise ValueError("No rooms found! Check state of congress API.")
    return rooms
