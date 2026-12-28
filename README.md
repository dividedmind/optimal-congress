# Optimal Congress

[![Python](https://img.shields.io/pypi/pyversions/optimal-congress.svg)](https://badge.fury.io/py/optimal-congress)
[![PyPI](https://badge.fury.io/py/optimal-congress.svg)](https://badge.fury.io/py/optimal-congress)
[![Pytest](https://github.com/top-on/optimal-congress/actions/workflows/pytest.yml/badge.svg)](https://github.com/top-on/optimal-congress/actions/workflows/pytest.yml)
[![pre-commit](https://github.com/top-on/optimal-congress/actions/workflows/pre-commit.yml/badge.svg)](https://github.com/top-on/optimal-congress/actions/workflows/pre-commit.yml)

Command Line Interface to find an optimal, personal schedule for the [40c3 congress](https://events.ccc.de/congress/2026/infos/).

## Optimization logic

The optimization relies on a simple 2-fold logic:

1. Find a personal schedule that maximizes the sum of 'rating scores' assigned to scheduled events.
2. The schedule must be feasible, i.e. the times of scheduled events must not overlap.

## Installation

```bash
pip install optimal-congress
```

With nix, you can run this application directly (contact [kaesaecracker](https://github.com/kaesaecracker) if this does not work):
```bash
nix run github:top-on/optimal-congress
```

## Available commands

`optimal-congress` provides the following commands:

```
$ optimal-congress -h

 Usage: optimal-congress [OPTIONS] COMMAND [ARGS]...

 Optimize your personal schedule for the 40c3.

╭─ Options ────────────────────────────────────────────────────────────────────────────╮
│ --verbose  -v        Include debug messages in output.                               │
│ --help     -h        Show this message and exit.                                     │
╰──────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────────────╮
│ fetch                  Fetch events and rooms from API, and update local cache.      │
│ decide                 Decide where to go next, by comparing two events at a time.   │
│ rate                   Interactively rate those events that have not been rated yet. │
│ ratings                List all latest ratings.                                      │
│ optimize               Optimize the schedule based on ratings.                       │
│ next                   List next upcoming events, filtered by minimum rating.        │
│ dump                   Export all latest ratings to CSV, for bulk editing.           │
│ load                   Bulk import ratings from CSV.                                 │
│ version                Print version and exit.                                       │
╰──────────────────────────────────────────────────────────────────────────────────────╯
```

## Browser app

[`docs/index.html`](docs/index.html) is a self-contained version of the `decide` command
(see below). Download it and open it in a browser, or serve it with GitHub Pages: under
*Settings > Pages*, choose *Deploy from a branch*, and the `/docs` folder.

It loads the schedule from the congress API, and keeps a copy for when you are offline.
Answers and plan are stored in the browser, and are not shared with the command line tool.

## Quick start: where do I go next?

Rating every event upfront takes a while. Instead, compare two events at a time:

```
$ optimal-congress fetch
$ optimal-congress decide
```

`decide` goes through upcoming events chronologically, and only asks for the comparisons
needed to settle your next event:

- Your current favourite is `[1]`, a conflicting event is `[2]`. Answer `0` to never see
  either of them again, or `u` to undo.
- Once the next event is settled, exit, or press `p` to plan what comes after it.
- Exit at any time to see your favourite so far. Answers are saved, so you can come back
  whenever you want to know what is next. Events that have already started are skipped.
- Use `--from 15:30` if you are busy until then.
- With dozens of parallel events, settling the next one can take many comparisons. Narrow
  them down with `--language en` and `--assembly ccc` (the main program). `--assembly` can
  be repeated.

Unlike `optimize`, which maximizes the sum of ratings, `decide` builds a schedule in which
every skipped event overlaps with a scheduled event that you prefer (or was dismissed).
It never trades a favourite for two lesser events. Existing ratings are used where
available, to avoid asking.

## Example Workflow

1. Fetch events and rooms from congress API:

```
$ optimal-congress fetch

Fetching events and rooms from API...
Fetched 49 events and 58 rooms from API.

Comparing API with cache...
Found 0 new events, and 0 removed events.

Updating cache...
Done.
```

2. Interactively rate events, if not already rated:

```
$ optimal-congress rate

Unrated event (1/65):

2023-12-28 20:15 - 20:55

Lützerath Lebt! Einblicke in den Widerstand

You can't evict a movement! Der Energiekonzern RWE wird noch Jahre brauchen, die Kohle unter Lützi abzubaggern: Der Kampf gegen die Kohle und für Klimagerechtigkeit geht weiter!

https://events.ccc.de/congress/2023/hub/en/event/lutzerath_lebt_einblicke_in_den_widerstand

Rate from 0 to 10 (Enter to exit):
```

3. Review you current ratings:

```
$ optimal-congress ratings

loading events and ratings from cache...

Latest ratings:
- Rating: 8.0 - Amateurfunk als Hilfe in Not- und Katastrophenfäll..https://events.ccc.de/congress/2023/hub/en/event/amateurfunk-als-hilfe-in-not-und-katastrophenfalle
- Rating: 8.0 - InfraNodus: Reveal Non-Obvious and Find the Gaps w..https://events.ccc.de/congress/2023/hub/en/event/infranodus-reveal-non-obvious-and-find-the-gaps-wi
```

4. Optimize your personal schedule:

```
$ optimal-congress optimize

loading events, ratings, and rooms from cache...

Scheduled events:
- Wed 27 10:30-11:00 Saal 1..........37C3: Feierliche Eröffnung................https://events.ccc.de/congress/2023/hub/en/event/37c3_feierliche_eroffnung
- Wed 27 11:00-11:40 Saal Granville..The Trouble with Green Electricity Certi..https://events.ccc.de/congress/2023/hub/en/event/the_trouble_with_green_electricity_certificates
...
```

## Testing

Testing of this library relies on `pytest`.
Tests are split into unit tests (`tests/unit`) and integration tests (`tests/integration`).

To run all tests, use: `poetry run pytest`

Note that the unit tests are executed automatically in the CI pipeline (see `.github/workflows/pytest.yml`).

## Long-term Roadmap

- add latest UI examples to README
- use rich table for `next` view
- output more/all information with associated events (see [feature request](https://github.com/top-on/optimal-congress/issues/3) and [example](https://www.willmcgugan.com/blog/tech/post/real-working-hyperlinks-in-the-terminal-with-rich/) for more compact hyperlinks with `rich`)
- change rating scheme, to minimize effort and maximize flexibility (see [feature request](https://github.com/top-on/optimal-congress/issues/4)),<br>
e.g. by first marking favorites, and only requiring relative ratings for conflicting favorites
- test export of schedule to iOS app via QR code (same format as halfnarp)
