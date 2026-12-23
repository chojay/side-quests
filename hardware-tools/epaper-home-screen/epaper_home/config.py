"""One JSON file says which entities the pages show. See config.example.json.

A mistake in it stops the program at the start and is named, because later it would only be a page that is wrong or empty.
"""
import json
import os
from datetime import datetime

from . import rules

PAGE_NAMES = ("running", "doors", "batteries", "climate", "utilities")

DEFAULTS = {
    "host": "",                     # the address to listen on; "" = all, which the panel needs unless you name the right one
    "port": 8480,
    "data_dir": "data",             # caches and the page state, next to the config file
    "refresh_min": 5,               # how often the server reads Home Assistant
    "stale_after_min": 20,          # older states are drawn as unknown
    "low_battery": 20,              # percent
    "co2_limit": 1000,              # ppm; the line on the air bars
    "temperature_unit": "°C",       # only the label: values are shown as they come from Home Assistant
    "panel_inverts": True,          # see "Black and white come out swapped" in GOTCHAS.md
    "weather": None,
    "outdoor_aqi": None,
    "rotation": {},
    "appliances": [],
    "todo": [],
    "doors": [],
    "air": [],
    "leaks": [],
    "batteries": [],
    "climate": [],
    "utilities": {},
}
ROTATION = {
    "pages": [[name, 4] for name in PAGE_NAMES],            # [page, minutes]
    "button_hold_min": 12,          # a page picked with the button stays this long
    "alarm_refresh_min": 3,         # while a leak sensor is wet
    "night": {"from": 23, "to": 7, "page": "doors", "sleep_min": 45},
}
UTILITIES = {"meters": []}
ROOM_FOR = {"appliances": 7, "doors": 4, "air": 3, "leaks": 4, "climate": 4, "meters": 3}     # rows that fit; tests/test_layout.py
MIN_PAGE_MIN = 3                    # e-paper makers advise at least 180 s between full refreshes

NUMBER, TEXT, CLOCK = (int, float), str, "HH:MM"
COST_WORDS = ("heat", "cool", "fan")                        # not Home Assistant's own "heating" and "cooling"
KEYS = {                            # section: ({required key: type}, {optional key: type})
    "appliances": ({"name": TEXT, "status": TEXT, "running_states": list},
                   {"paused_states": list, "total_min": TEXT, "ends_at": TEXT, "progress": TEXT, "place": TEXT}),
    "todo": ({"job": TEXT, "entity": TEXT}, {"below": NUMBER, "is": TEXT, "note": TEXT}),
    "doors": ({"name": TEXT, "lock": TEXT}, {"battery": TEXT, "auto_lock_min": NUMBER + (type(None),), "locks_daily_at": CLOCK}),
    "air": ({"name": TEXT, "co2": TEXT}, {"battery": TEXT}),
    "leaks": ({"name": TEXT, "sensor": TEXT}, {"battery": TEXT}),
    "batteries": ({"title": TEXT, "items": dict}, {"kind": TEXT, "hub": TEXT, "rechargeable": bool}),
    "climate": ({"name": TEXT, "entity": TEXT}, {"cost_per_hour": dict}),
    "meters": ({"name": TEXT, "unit": TEXT, "csv": TEXT, "price": NUMBER},
               {"decimals": int, "whole_steps": bool, "fixed_per_month": NUMBER}),
}


class ConfigError(ValueError):
    pass


def load(path):
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    return prepare(raw, os.path.dirname(os.path.abspath(path)))


def prepare(raw, folder="."):
    """Every mistake named, defaults filled in, relative paths made absolute."""
    cfg = _with_defaults("", raw, DEFAULTS)
    rot = cfg["rotation"] = _with_defaults("rotation: ", cfg["rotation"], ROTATION)
    rot["night"] = _with_defaults("rotation, night: ", rot["night"], ROTATION["night"])
    cfg["utilities"] = _with_defaults("utilities: ", cfg["utilities"], UTILITIES)
    for hour in ("from", "to"):
        if not (isinstance(rot["night"][hour], int) and 0 <= rot["night"][hour] <= 23):
            raise ConfigError("rotation, night: %r must be a whole hour from 0 to 23" % hour)
    if not rot["pages"]:
        raise ConfigError("rotation needs at least one page")
    for entry in rot["pages"]:
        if not (isinstance(entry, (list, tuple)) and len(entry) == 2 and _is(entry[1], NUMBER)):
            raise ConfigError("rotation: a page is written [name, minutes], not %s" % json.dumps(entry))
    for name in [p for p, _ in rot["pages"]] + [rot["night"]["page"]]:
        if name not in PAGE_NAMES:
            raise ConfigError("no page called %r; pages are %s" % (name, ", ".join(PAGE_NAMES)))
    rot["pages"] = [(name, max(MIN_PAGE_MIN, float(minutes))) for name, minutes in rot["pages"]]
    if cfg["co2_limit"] <= rules.OUTDOOR_CO2:
        raise ConfigError("co2_limit must be above %d, the level of outdoor air" % rules.OUTDOOR_CO2)

    for section, keys in KEYS.items():
        items = cfg["utilities"]["meters"] if section == "meters" else cfg[section]
        if len(items) > ROOM_FOR.get(section, len(items)):
            raise ConfigError("%s: the page has room for %d, the config lists %d" % (section, ROOM_FOR[section], len(items)))
        for number, item in enumerate(items, 1):
            _check_item(section, number, item, *keys)
    lines = rules.battery_columns([len(group["items"]) for group in rules.battery_plan(cfg)])[1]
    if lines > rules.BATTERY_LINES:
        raise ConfigError("batteries: too many for the page. The longest column needs %.0f lines and has room for %d; the largest "
                          "group sets it, so split that one or leave some out" % (lines, rules.BATTERY_LINES))

    cfg["data_dir"] = os.path.join(folder, cfg["data_dir"])
    cfg["utilities"]["meters"] = [dict(m, csv=os.path.join(folder, m["csv"])) for m in cfg["utilities"]["meters"]]
    return cfg


def _is(value, kind):
    if kind == CLOCK:
        try:
            return bool(datetime.strptime(value, "%H:%M"))
        except (TypeError, ValueError):
            return False
    if isinstance(value, bool):                             # for Python True is also the number 1
        return kind is bool
    return isinstance(value, kind)


def _with_defaults(where, raw, defaults):
    if not isinstance(raw, dict):
        raise ConfigError("%sa JSON object is needed here" % where)
    unknown = set(raw) - set(defaults)
    if unknown:
        raise ConfigError("%sunknown setting: %s" % (where, ", ".join(sorted(unknown))))
    for key, value in raw.items():
        default = defaults[key]
        kind = (str, type(None)) if default is None else NUMBER if _is(default, NUMBER) else type(default)
        if not _is(value, kind):
            raise ConfigError("%s%r has the wrong type of value: %s" % (where, key, json.dumps(value)))
    return dict(defaults, **raw)


def _check_item(section, number, item, required, optional):
    """One entry of a list. The error names it, because a list can be long."""
    if not isinstance(item, dict):
        raise ConfigError("%s, entry %d: a JSON object is needed here" % (section, number))
    where = "%s, entry %d (%s)" % (section, number, item.get("name") or item.get("job") or item.get("title") or "no name")
    missing, unknown = set(required) - set(item), set(item) - set(required) - set(optional)
    if missing:
        raise ConfigError("%s: missing: %s" % (where, ", ".join(sorted(missing))))
    if unknown:
        raise ConfigError("%s: unknown setting: %s" % (where, ", ".join(sorted(unknown))))
    for key, value in item.items():
        kind = dict(required, **optional)[key]
        if not _is(value, kind):
            raise ConfigError("%s: %r has the wrong type of value: %s" % (where, key, json.dumps(value)))
        inside = value.values() if kind is dict else value if kind is list else ()
        if not all(_is(v, NUMBER if key == "cost_per_hour" else TEXT) for v in inside):
            raise ConfigError("%s: a wrong type of value inside %r" % (where, key))
        if key == "cost_per_hour" and set(value) - set(COST_WORDS):
            raise ConfigError("%s: cost_per_hour: unknown setting: %s; it takes %s" % (
                where, ", ".join(sorted(set(value) - set(COST_WORDS))), ", ".join(COST_WORDS)))


def button_order(rotation):
    """The pages the green button goes through: those of the rotation, each once, in the same order."""
    return list(dict.fromkeys(name for name, _ in rotation["pages"]))


def _entities(items, *keys):
    return {item[k] for item in items for k in keys if item.get(k)}


def state_entities(cfg):
    """Every entity whose present state a page needs."""
    ids = _entities(cfg["appliances"], "status", "progress", "place", "ends_at", "total_min")
    ids |= _entities(cfg["todo"], "entity") | _entities(cfg["doors"], "lock", "battery")
    ids |= _entities(cfg["air"], "co2", "battery") | _entities(cfg["leaks"], "sensor", "battery")
    ids |= _entities(cfg["climate"], "entity")
    ids |= {e for group in cfg["batteries"] for e in group["items"].values()}
    return ids | {e for e in (cfg["weather"], cfg["outdoor_aqi"]) if e}


def history_entities(cfg):
    """Entities whose past matters: when a cycle began, how long a door stays unlocked."""
    return _entities(cfg["appliances"], "status") | _entities(cfg["doors"], "lock")


def climate_entities(cfg):
    return _entities(cfg["climate"], "entity")
