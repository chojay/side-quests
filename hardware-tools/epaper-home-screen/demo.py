#!/usr/bin/env python3
"""Draw every page from an invented household: no Home Assistant, no panel, no network.

    python demo.py                              # 800 x 480 pictures in demo-output/, exactly what the panel would get
    python demo.py --out images --scale 2       # the pictures of the README

Three sets: a normal day, a bad day (a leak, two unlocked doors, stale air, low batteries, a dead meter feed), and no
data at all. The clock is fixed and the "measurements" come from a seeded generator, so every run writes the same bytes
(another Pillow version may place a few pixels of a letter differently). All names, prices, times and readings are made up.
"""
import argparse
import os
import random
from datetime import date, datetime, timedelta

from PIL import Image, ImageDraw

from epaper_home import config, pages
from epaper_home.draw import H, W, font
from epaper_home.snapshot import Snapshot
from epaper_home.timefmt import midnight

HERE = os.path.dirname(os.path.abspath(__file__))
NOW = datetime(2030, 5, 15, 18, 24).timestamp()             # a Wednesday, in whatever time zone this machine has
TODAY = date(2030, 5, 15)
MIN, HOUR = 60, 3600


def at(day_offset, hour, minute=0):
    """A clock time some days from TODAY."""
    return midnight(TODAY + timedelta(days=day_offset)) + hour * HOUR + minute * MIN


def iso(t):
    return datetime.fromtimestamp(t).astimezone().isoformat()


def states(values, attributes):
    return {e: {"state": str(v), "attributes": attributes.get(e, {}), "last_changed": iso(NOW - 40 * MIN)} for e, v in values.items()}


# ---------- a normal day ----------
VALUES = {
    "weather.home": "partlycloudy", "sensor.outdoor_aqi": 34,
    "sensor.dishwasher_status": "washing", "sensor.dishwasher_program_minutes": 165,
    "sensor.dishwasher_finish_time": iso(at(0, 19, 20)),    # one hour short on purpose: 17:35 + 165 min is 20:20
    "vacuum.robot_vacuum": "cleaning", "sensor.robot_vacuum_progress": 62, "sensor.robot_vacuum_room": "Library",
    "sensor.washer_dryer_status": "off", "sensor.car_charger_status": "idle", "switch.drip_irrigation": "off",
    "sensor.water_softener_salt": 11, "sensor.fig_tree_soil_moisture": 19,
    "binary_sensor.dehumidifier_tank_full": "off", "sensor.range_hood_filter_life": 58,
    "lock.courtyard": "unlocked", "sensor.courtyard_battery": 71,
    "lock.music_room": "locked", "sensor.music_room_battery": 88,
    "lock.darkroom": "locked", "sensor.darkroom_battery": 46,
    "sensor.office_co2": 742, "sensor.office_co2_battery": 93, "sensor.library_co2": 588, "sensor.library_co2_battery": 67,
    "binary_sensor.aquarium_leak": "off", "sensor.aquarium_leak_battery": 97,
    "binary_sensor.greenhouse_leak": "off", "sensor.greenhouse_leak_battery": 84,
    "binary_sensor.seed_shelf_leak": "off", "sensor.seed_shelf_leak_battery": 100,
    "binary_sensor.print_room_leak": "off", "sensor.print_room_leak_battery": 72,
    "sensor.studio_battery": 81, "sensor.loft_battery": 64, "sensor.sunroom_battery": 39, "sensor.pantry_battery": 90,
    "sensor.attic_battery": 55,
    "sensor.studio_blind_battery": 76, "sensor.loft_blind_battery": 17, "sensor.library_blind_battery": 52,
    "binary_sensor.ceiling_fan_remote_battery": "off", "binary_sensor.speaker_remote_battery": "off",
    "climate.whole_house": "heat_cool", "climate.studio_heater": "heat", "climate.loft_heat_pump": "cool",
}
ATTRIBUTES = {
    "weather.home": {"temperature": 19.4},
    "sensor.water_softener_salt": {"unit_of_measurement": "%"}, "sensor.range_hood_filter_life": {"unit_of_measurement": "%"},
    "climate.whole_house": {"hvac_action": "idle", "current_temperature": 21.7, "target_temp_low": 19.5, "target_temp_high": 25.5},
    "climate.studio_heater": {"hvac_action": "idle", "current_temperature": 20.9, "temperature": 20.0},
    "climate.loft_heat_pump": {"hvac_action": "cooling", "current_temperature": 24.8, "temperature": 23.0},
}


def spells(state_on, state_off, periods):
    """[(start, end), ...] as a state history that begins in the off state."""
    out = [(at(-9, 0), state_off)]
    for start, end in periods:
        out += [(start, state_on), (end, state_off)]
    return out


def lock_history(rng, timer_min):
    """A door opened a few times a day that locks itself `timer_min` minutes later; now and then somebody is faster."""
    periods = []
    for day in range(-8, 0):
        for hour in (8, 13, 17):
            start = at(day, hour, rng.randrange(50))
            periods.append((start, start + (timer_min if rng.random() < 0.8 else 1) * MIN))
    return spells("unlocked", "locked", periods)


def history():
    rng = random.Random(41)
    return {
        "sensor.dishwasher_status": spells("washing", "off", [(at(-1, 19, 5), at(-1, 21, 50)), (at(0, 17, 35), NOW)])[:-1],
        "vacuum.robot_vacuum": spells("cleaning", "docked", [(at(0, 17, 55), NOW)])[:-1],
        "sensor.washer_dryer_status": spells("washing", "off", [(at(0, 9, 30), at(0, 12, 45))]),
        "sensor.car_charger_status": spells("charging", "idle", [(at(-2, 22, 10), at(-1, 3, 35))]),
        "switch.drip_irrigation": spells("on", "off", [(at(0, 6, 0), at(0, 6, 25))]),
        "lock.courtyard": lock_history(rng, 8) + [(NOW - 5 * MIN, "unlocked")],
        "lock.music_room": [(at(-9, 0), "locked")],
        "lock.darkroom": [(at(-9, 0), "locked")],
    }


def climate_history(rng):
    """A week of short runs: heating before breakfast, cooling in the afternoon, a fan now and then."""
    def runs(waiting, plan):
        series = [(at(-7, 0), waiting)]
        for day in range(-6, 1):
            for word, hour, longest, chance in plan:
                if rng.random() < chance:
                    start = at(day, hour, rng.randrange(30))
                    end = start + rng.uniform(0.3, 1.0) * longest * HOUR
                    if start < NOW:
                        series += [(start, word), (end, waiting)] if end < NOW else [(start, word)]
        return series

    loft = runs("idle", [("heat", 6, 1.6, 0.5), ("fan", 11, 3.0, 0.7), ("cool", 15, 3.0, 0.9)])
    return {"climate.whole_house": runs("idle", [("heat", 5, 3.2, 1.0), ("cool", 15, 2.4, 0.5)]),
            "climate.studio_heater": runs("idle", [("heat", 8, 4.5, 0.8), ("heat", 20, 2.0, 0.4)]),
            "climate.loft_heat_pump": [p for p in loft if p[0] < at(0, 17, 30)] + [(at(0, 17, 30), "cool")]}


def usage(rng, last):
    """Daily amounts for the seven weeks up to `last`. The water meter moves in whole cubic meters only."""
    out = {"Electricity": {}, "Water": {}, "Gas": {}}
    flowed = counted = 0.0
    for back in range(49, -1, -1):
        day = last - timedelta(days=back)
        weekend = day.weekday() >= 5
        out["Electricity"][day] = round(rng.uniform(6.0, 10.0) + 2.5 * weekend, 1)
        out["Gas"][day] = round(rng.uniform(1.5, 5.0), 1)
        flowed += rng.uniform(0.4, 1.4)
        out["Water"][day] = float(int(flowed) - int(counted))
        counted = flowed
    return out


def normal_day():
    return Snapshot(NOW, states(VALUES, ATTRIBUTES), history(), climate_history(random.Random(5)), usage(random.Random(12), TODAY - timedelta(days=1)))


# ---------- a bad day ----------
def bad_day():
    values = dict(VALUES, **{
        "weather.home": "sunny", "sensor.outdoor_aqi": 163, "binary_sensor.print_room_leak": "on",
        "lock.darkroom": "unlocked", "sensor.darkroom_battery": 7,
        "sensor.office_co2": 1480, "sensor.library_co2": 1130, "sensor.library_co2_battery": 14,
        "sensor.aquarium_leak_battery": 12, "sensor.loft_blind_battery": 4, "binary_sensor.speaker_remote_battery": "on",
        "sensor.studio_battery": "unavailable", "sensor.loft_battery": "unavailable", "sensor.attic_battery": "unavailable",
        "binary_sensor.dehumidifier_tank_full": "on", "sensor.range_hood_filter_life": 6,
        "sensor.washer_dryer_status": "washing", "sensor.washer_dryer_program_minutes": 195,
        "climate.studio_heater": "unavailable",
    })
    attributes = dict(ATTRIBUTES, **{"weather.home": {"temperature": 31.2}})
    past = history()
    past["lock.courtyard"][-1] = (NOW - 26 * MIN, "unlocked")               # its timer had 8 minutes
    past["lock.darkroom"].append((at(0, 17, 25), "unlocked"))
    past["sensor.washer_dryer_status"].append((at(0, 16, 50), "washing"))
    runs = climate_history(random.Random(5))
    runs["climate.studio_heater"] = [(at(-9, 0), None)]                     # unavailable is a row of its own, not an empty history
    amounts = usage(random.Random(12), TODAY - timedelta(days=1))
    amounts["Water"] = {d: v for d, v in amounts["Water"].items() if d <= TODAY - timedelta(days=11)}
    return Snapshot(NOW, states(values, attributes), past, runs, amounts)


def no_data():
    """Home Assistant stopped answering 44 minutes ago, and there are no meter files."""
    return Snapshot(NOW, read_at=at(0, 17, 40))


SETS = (("normal", normal_day), ("bad-day", bad_day), ("no-data", no_data))


# ---------- pictures ----------
def contact_sheet(tiles):
    """[(caption, page image)] in two columns, each in a plain panel frame."""
    gap, frame, caption = 56, 16, 52
    cell_w, cell_h = W + 2 * frame, H + 2 * frame + caption
    rows = (len(tiles) + 1) // 2
    sheet = Image.new("L", (2 * cell_w + 3 * gap, rows * cell_h + (rows + 1) * gap - 20), 236)
    d = ImageDraw.Draw(sheet)
    for k, (words, picture) in enumerate(tiles):
        x, y = gap + (k % 2) * (cell_w + gap), gap + (k // 2) * (cell_h + gap)
        d.text((x + 4, y), words, font=font("head"), fill=40)
        d.rounded_rectangle((x, y + caption, x + cell_w - 1, y + caption + H + 2 * frame - 1), 14, fill=70)
        sheet.paste(picture.convert("L"), (x + frame, y + caption + frame))
    return sheet


CAPTIONS = {"running": "Running now, and to do", "doors": "Doors, air and water leaks", "batteries": "Batteries",
            "climate": "Heating and cooling", "utilities": "Utilities"}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", default=os.path.join(HERE, "demo-output"), help="folder for the pictures")
    parser.add_argument("--scale", type=int, default=1, help="whole-number enlargement; the panel itself is scale 1")
    args = parser.parse_args()
    cfg = config.load(os.path.join(HERE, "config.example.json"))
    drawn = {}
    for set_name, make in SETS:
        snap = make()
        os.makedirs(os.path.join(args.out, set_name), exist_ok=True)
        for number, name in enumerate(config.PAGE_NAMES, 1):
            picture = drawn[set_name, name] = pages.draw(name, snap, cfg).image
            path = os.path.join(args.out, set_name, "%d-%s.png" % (number, name))
            picture.resize((W * args.scale, H * args.scale), Image.NEAREST).save(path, optimize=True)
            print(path)
    pair = [("An ordinary evening", drawn["normal", "doors"]), ("The same page when three things need a person", drawn["bad-day", "doors"])]
    tiles = [(CAPTIONS[name], drawn["normal", name]) for name in config.PAGE_NAMES]
    tiles.append(("Running now, and to do, on a bad day", drawn["bad-day", "running"]))
    for name, chosen in (("hero.png", pair), ("contact-sheet.png", tiles)):
        path = os.path.join(args.out, name)
        contact_sheet(chosen).save(path, optimize=True)
        print(path)


if __name__ == "__main__":
    main()
