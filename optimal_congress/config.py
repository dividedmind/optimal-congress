"""App configuration."""

from pathlib import Path

# URLS
API_EVENTS = "https://api.events.ccc.de/congress/2026/events"
API_ROOMS = "https://api.events.ccc.de/congress/2026/rooms"
API_SCHEDULE = "https://api.events.ccc.de/congress/2026/schedule.v2.json"
HUB_EVENT_ROUTE = "https://events.ccc.de/congress/2026/hub/en/event"

# folders to store serialized data
DIR_RATINGS_CACHE = Path.home() / ".cache/congress_optimizer/ratings"
DIR_COMPARISONS_CACHE = Path.home() / ".cache/congress_optimizer/comparisons"
DIR_EVENTS_CACHE = Path.home() / ".cache/congress_optimizer/events"
DIR_ROOMS_CACHE = Path.home() / ".cache/congress_optimizer/rooms"
