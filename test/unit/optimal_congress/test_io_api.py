"""Unit tests for API helper functions."""

from optimal_congress.io.api import (
    _load_events_from_schedule,
    _load_rooms_from_schedule,
)


def test_load_events_and_rooms_from_schedule():
    """Test loading events and rooms from schedule dict."""
    schedule_data = {
        "schedule": {
            "version": "1.0",
            "conference": {
                "rooms": [
                    {
                        "guid": "1f2ddfbc-7e8c-5af7-b018-ccdac5b7f5c2",
                        "name": "access",
                        "parent": {
                            "name": "CCC",
                            "slug": "ccc",
                        },
                    }
                ]
            },
            "events": [
                {
                    "guid": "67fc59ed-a487-5e7c-97bf-1a508a460e10",
                    "title": "40C3: Opening Ceremony",
                    "slug": "40c3-opening-ceremony",
                    "track": {"slug": "chaos-community-creations"},
                    "meta": {"assembly": "ccc"},
                    "room": {
                        "guid": "1f2ddfbc-7e8c-5af7-b018-ccdac5b7f5c2",
                        "name": "access",
                    },
                    "languages": ["de-DE"],
                    "description": {"en": "Opening ceremony description"},
                    "start": "2026-12-27T11:00:00+01:00",
                    "end": "2026-12-27T11:30:00+01:00",
                }
            ],
        }
    }

    events = _load_events_from_schedule(schedule_data)
    assert len(events) == 1
    event = next(iter(events))
    assert event.name == "40C3: Opening Ceremony"
    assert event.slug == "40c3-opening-ceremony"
    assert event.track == "chaos-community-creations"
    assert event.assembly == "ccc"
    assert event.language == ["de"]
    assert event.description == "Opening ceremony description"

    rooms = _load_rooms_from_schedule(schedule_data)
    assert len(rooms) == 1
    room = next(iter(rooms))
    assert room.name == "access"
    assert room.assembly == "CCC"
