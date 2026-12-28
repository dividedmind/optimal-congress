"""Integration tests for API functions."""

from optimal_congress.io.api import fetch_events, fetch_rooms


def test_fetch_events():
    """Test fetching events from the API."""
    events = fetch_events()
    assert len(events) > 0


def test_fetch_rooms():
    """Test fetching rooms from the API."""
    rooms = fetch_rooms()
    assert len(rooms) > 0
