# E-paper home screen: five glanceable pages from Home Assistant

![The doors page twice: on an ordinary evening every row is white; on a bad day two unlocked doors and a leak are black rows](images/hero.png)

A 7.5-inch black-and-white e-paper panel (Seeed reTerminal E1001, 800 x 480, ESP32-S3) that shows a whole household what is running, what is unlocked and what needs a hand. A small Python server draws every page from Home Assistant data as one 1-bit picture. The ESPHome firmware only wakes, downloads the picture, shows it and sleeps, so a new layout never needs a new flash.

Home Assistant already knows whether the dishwasher is done, which door is still unlocked and which battery is about to die. The trouble is where it says so: in an app, on a phone, behind an unlock and three taps, and only to the person who set it up. The itch was a screen in a common area that anyone can read in passing, without touching anything, and that does not glow at night.

E-paper is good at that. The price is two colors, no touch and a refresh that takes seconds. So the work here is less "how do I get data on a panel" and more "what has to be true for a person to read this correctly in two seconds, on the way past".

See every page now, with no Home Assistant and no panel. Everything in the pictures is an invented household:

```bash
cd hardware-tools/epaper-home-screen
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt     # Pillow, nothing else
python demo.py                      # 15 pages, the picture above and a contact sheet in demo-output/
```

Status: this folder is a cleaned-up rewrite, tested on invented data only. What that leaves open is under [Limits](#limits).

## The pages

![Contact sheet of the demo: running now and to do, doors with air and water leaks, batteries, heating and cooling, utilities, and the to-do list on a bad day](images/contact-sheet.png)

| Page | It answers |
|---|---|
| Running now, to do | What is running and when is it done? What needs a hand, a leak and an unlocked door first? |
| Doors, air and leaks | Is a door unlocked that will not lock itself? Is the air stale? Is water where it should not be? |
| Batteries | Which one is next, out of all of them? |
| Heating and cooling | What runs right now, and how much did each unit run on each of the last seven days? |
| Utilities | What did each of the last seven days cost, and what would the bills for 30 such days be? |

`images/` has each of them three times: a [normal day](images/normal), a [bad day](images/bad-day) (a leak, two unlocked doors, stale air, low batteries, silent sensors, a dead meter feed) and an evening on which Home Assistant has stopped answering, with [no data at all](images/no-data). Design for the bad day first: that is when somebody needs the page.

## How it works

```mermaid
sequenceDiagram
    participant H as Home Assistant
    participant S as Server, Python
    participant P as Panel, ESPHome
    loop every 5 minutes, in the background
        S->>H: read states and history
        H-->>S: JSON, kept in a disk cache
    end
    loop every page
        Note over P: wakes up
        P->>S: GET /device/screen.png
        S-->>P: 800 x 480 PNG, 1 bit per pixel
        Note over P: refreshes the e-paper
        P->>S: GET /device/sleep
        S-->>P: seconds until the next page
        Note over P: deep sleep, the picture stays
    end
```

**The server draws, the panel only shows.** The firmware knows nothing about pages. It wakes, downloads one picture, asks how long to sleep, and sleeps. A new layout is a restart of a Python program, never a new flash.

**The page state lives on the server.** It moves only when the panel itself asks (`/device/...`); looking at the pages in a browser changes nothing. It is written to disk, so a restarted server still knows which page is up. The green button goes to the next page of the rotation and holds it for 12 minutes, the right white button refreshes the same page, a leak sensor that turns wet brings the doors page even while another one is held, and at night one page stays with rare refreshes. The times are in the config.

**Drawing never waits for the network.** Reads happen in a background thread, one at a time, and each fails alone and keeps its last good copy. The "as of" time in the header is the time of the read, not of the drawing. States older than 20 minutes are drawn as unknown and the header changes to "last read 5:40 pm", so a door cannot read "Locked" from a cache that nobody noticed had died.

**It only reads.** The code asks Home Assistant for states and for history, both with GET, and has no function that sends a command.

| File | What it does |
|---|---|
| [`demo.py`](demo.py) | The invented household and all pictures; the clock is fixed and the random numbers are seeded, so two runs write the same bytes |
| [`epaper_home/rules.py`](epaper_home/rules.py) | What the data means: when a cycle ends, which door needs a person, what belongs on the list |
| [`epaper_home/pages.py`](epaper_home/pages.py) | The five pages |
| [`epaper_home/draw.py`](epaper_home/draw.py) | A 1-bit canvas that remembers every box it draws |
| [`epaper_home/homeassistant.py`](epaper_home/homeassistant.py), [`snapshot.py`](epaper_home/snapshot.py) | The REST reads, the disk cache, and the plain data one picture is drawn from |
| [`epaper_home/rotation.py`](epaper_home/rotation.py), [`server.py`](epaper_home/server.py) | Which page, for how long; the HTTP server |
| [`epaper_home/config.py`](epaper_home/config.py) | The config file; a mistake in it is named at the start |
| [`firmware/`](firmware/) | The ESPHome config for the panel |

## Rules for a chart that gets two seconds

The rules that every page follows:

- **Every bar carries its number and its unit.** A bar alone says "more than the other one". More what?
- **Every column has a weekday and a date, and all rows of a page share the same days and one scale.** Two charts on one page with different time axes will be compared anyway, wrongly. "Today" stands above its weekday, not in place of it.
- **Every average names its period**, and an estimate looks like one: "Done About 8:20 pm", rounded to five minutes.
- **Black is reserved.** A black row or box needs a person: an unlocked door, a leak, a battery that is empty or stopped reporting, data that has stopped ("Old: to May 4"). It has one other meaning, on the heating page: HEAT, COOL or FAN in black runs right now. The to-do list stays white, because every line on it is a job.
- **A waiting heater is not a heating heater.** The tag says HEAT only while it heats; at its setpoint it says IDLE.
- **Every to-do line comes from a sensor, so it clears itself.** On a panel without touch, a list that needs ticking off goes out of date.
- **Missing data looks missing**: `--`, "Unknown", "Offline", "Old: to May 4". Never the last value dressed up as the present one, and "Air Is Fine" only when every monitor has reported. No zero either: a heater that nobody heard from has `--` for its hours, not `0 h`, and one meter reading is not a week.
- **Say what a page cannot know.** The demo's water meter counts whole cubic meters, so its days jump between $0.00 and $4.00, and the page says why.
- **A bar that does not start at zero says so.** The title over the CO₂ bars ends in "Bars From 400": 400 ppm is about the level outdoors. The tick is the 1,000 ppm limit.

<p><img src="images/normal/4-climate.png" width="640" alt="Heating and cooling page: three units with what each does now, its hours and cost today, and a bar with its number for each of seven days"></p>
<p><img src="images/normal/5-utilities.png" width="640" alt="Utilities page: electricity, water and gas, each with its 7-day average, a cost bar for each of seven days, and three estimated bills"></p>

## Three things that were not obvious

**An end time can be wrong by whole hours.** One appliance integration first reported end times that had lost their whole hours, so a cycle of several hours showed as done in under an hour. The page takes the start plus the stated length, and believes the reported end only when the two agree to within 30 minutes. The demo has this fault built in: the dishwasher started at 5:35 pm on a 165-minute program, its integration says 7:20 pm, and the page says 8:20 pm.

**A lock's timer can be learned.** Many smart locks do not tell Home Assistant after how many minutes they lock themselves, but the past gives it away: many unlocked spells of one length. With that number the page can tell "Locks Itself About 6:27 pm" from "Auto-Lock Is Late, Check". Two traps are in [GOTCHAS.md](GOTCHAS.md): any regular habit looks like a very long timer, and a history that is read too rarely invents late locks.

**One hub is not five sensors.** When three or more sensors behind the same hub go silent, the list says "Check the Sensor Hub, 3 Offline" instead of sending someone around the house.

## The part worth reading: [GOTCHAS.md](GOTCHAS.md)

What went wrong, as Symptom / Cause / Fix, with the test that holds each fix in place.

## Setup

1. **Copy the config.** `cp config.example.json config.json` and put in your entities. Every section is optional. For a page without entities, take it out of `rotation.pages`; the green button and the page count then skip it too. The night page is set apart, under `rotation.night`.
2. **Look at your own pages first.** Create a long-lived access token in your Home Assistant profile (a separate user without administrator rights is enough for reading), then:

   ```bash
   export HASS_URL=http://homeassistant.local:8123
   export HASS_TOKEN=...
   python -m epaper_home --config config.json --once my-pages     # five PNGs, and a list of entity names that do not exist
   ```

3. **Run the server** on any computer that is always on: `python -m epaper_home --config config.json`, then open `http://localhost:8480/`.
4. **Flash the panel**, a [Seeed reTerminal E1001](https://wiki.seeedstudio.com/getting_started_with_reterminal_e1001/): copy `firmware/secrets.example.yaml` to `firmware/secrets.yaml` and fill it in (`server_url` is the address of the computer from step 3). The file needs [ESPHome](https://esphome.io/guides/installing_esphome) 2026.12.1 or newer, and that needs Python 3.12 or newer, so give it an environment of its own:

   ```bash
   python3.12 -m venv .venv-esphome     # or any newer Python that ESPHome supports
   .venv-esphome/bin/pip install "esphome>=2026.12.1"
   .venv-esphome/bin/esphome run firmware/epaper-home-screen.yaml
   ```

   The first flash goes over USB. Later ones can go over the air: hold the left white button while the panel wakes, and it stays awake for ten minutes.

The demo and the server run on Python 3.9 or newer; only the flash tool needs the newer one. Another 800 x 480 panel works if it can download a PNG; set `panel_inverts` to `false` if black and white come out swapped.

### Notes on the config

A misspelled key or a wrong type stops the program at the start, with the name of the entry.

| Section | Notes |
|---|---|
| Top level | `temperature_unit` is only the label: set it to what your Home Assistant shows, nothing is converted. `low_battery` (percent) and `co2_limit` (ppm) are the limits on the pages, `refresh_min` is the time between reads, and `stale_after_min` the age at which states count as unknown. `host` is the address to listen on; empty means all |
| `rotation` | `pages` is a list of [page, minutes], at least 3 minutes each: e-paper makers advise 180 seconds between full refreshes. `night` has its hours, its page and its refresh time |
| `appliances` | Anything with a state: `running_states` say when it runs. `total_min`, `ends_at`, `progress` and `place` are optional entities. Some machines are `unavailable` while they are off. The page cannot tell that from a machine that lost its connection, so it counts such a one as silent and prints its last end as "Silent, Done Tue 10:15 am". If one goes straight from more than 30 minutes of that to running, nobody knows when the cycle began, so `total_min` gives it no end time and no bar, and its `ends_at` is not believed without that check. For such a machine leave `total_min` out, and the page shows `ends_at` as reported |
| `doors` | `auto_lock_min` is a number, `null` for "never", or left out to learn it. `locks_daily_at` is for a lock on a daily schedule |
| `todo` | A line appears when a number is at or `below` a limit, or when a state `is` something |
| `batteries` | Locks, leak sensors and air monitors are taken from their own sections; list the rest here. A `binary_sensor` shows OK or Low |
| `climate` | Hours come from Home Assistant's own history, so its recorder must keep at least 7 days (the default is 10). A device without the attribute `hvac_action`, or with a word in it that the code does not know, does not say when it runs; it shows ON, and `--` for its hours. A day on which a unit was silent for more than 2 % of the time, about half an hour, shows `--` too. `cost_per_hour` takes a price for `heat`, `cool` and `fan`. A unit that heats or cools without a price is named as left out of the total; fan hours without a price count as free |
| `utilities` | One CSV per meter with the columns `date` (YYYY-MM-DD) and `value`: one row per day, the amount used on that day. Rows of the same day add up; a row that cannot be read is logged, and its whole day is left out. Only today may be unfinished: the code cannot tell half a day from a cheap one. A meter gets a rate and a bill only when all of the last seven days have a value. Every meter has its own `price` and `fixed_per_month`, all invented round numbers in the example |

### Tests

In the environment from the top of this page. The tests draw pages, so they need Pillow too:

```bash
pip install -r requirements.txt     # if you skipped the demo
python -m unittest                  # 121 tests, no network, no panel
```

The layout test draws 52 situations on all five pages, among them every sensor at its worst at the same moment and seven weekdays in a row, and fails if any text or bar touches another one, stands closer to a word, a bar or a box than a few pixels, crosses the edge of a box or a line, leaves the canvas or found no room.

## Limits

- **It is not an alarm.** The panel learns about a leak when it wakes up: with the example settings up to about 11 minutes later by day and 50 minutes later at night. Let something that makes noise handle leaks.
- **No login.** The server tells anyone on the network which doors are unlocked. Keep it inside the home network and never forward its port.
- **Unlocked is not open.** The page reads locks, not door contacts. A door that stands open with its bolt out reads "Locked".
- **A dead server leaves the last picture up**, "Locked" included. Only the "as of" time gives it away.
- **Room for** 4 doors, 3 air monitors, 4 leak sensors, 4 heating units, 3 meters and 7 appliances. The batteries fill three columns of 16 lines, titles included, which is 36 batteries in groups of four. The config refuses more.
- **English, a 12-hour clock and dollars**, written into `timefmt.py` and `pages.py`.
- **Costs are estimates.** One average price per meter, no tiers, no time of use; heating costs are hours times a price per hour that you supply.
- **A stop of Home Assistant itself can leave no mark in its history.** A device that goes silent does. If the whole system was off for three hours, the last state before that counts on, so a heater that ran at that moment shows three hours too many.
- **A long pause makes an estimate early.** Start plus length does not know that a cycle was paused; the bar and the end time are then too optimistic.
- **Battery life is not measured.** Seeed quotes three months; do not expect that from a panel that wakes every few minutes. Plan for a cable or for longer page times.
- **Not flashed in exactly this form.** The firmware here is a cleaned-up version of firmware that runs on a panel, moved to the current ESPHome spelling of two blocks. It compiles with ESPHome 2026.12.2; this exact file has not run on a panel. ESPHome also announces that the display driver it uses, `waveshare_epaper`, will go away in version 2027.5.
- **The server in this folder is a rewrite too.** It has been run against the invented data and a stand-in for Home Assistant, not yet against a live one.

## AI-assisted build notes

Built with Claude in the loop: it wrote the code, I decided what the pages must answer and looked at every one of them.

What it bought:

- **Many drafts of one page.** The hard part was choosing, and a page that is a function of plain data can be redrawn, looked at and thrown away in seconds.
- **The learned lock timer.** Reading a setting that nobody exposes out of a lock's own history, both traps included, is a small analysis that is easy to skip by hand. The demo shows it on invented history.
- **Tests that are unpleasant on purpose**, such as every sensor at its worst at once.

Where it confidently failed:

- **Green tests, unreadable pages.** With all tests passing, a first-time reader found eight misreadings, among them a chart without units, two charts on one page with different time axes, and a heater shown as heating while it only waited. The rules above are the fixes.
- **An all-clear from silent sensors.** A reviewer switched off every lock in the demo, and the page said "No Door Needs You" above three unknown doors. The headlines had been written for good data and for no data, not for the case in between.
- **A zero for "nobody knows".** Given a heater that was offline all week, the heating page printed "Not Used", "0 h" and "$0.00", and one recent meter reading became a 7-day average and a bill. The demo had a silent heater, but one with an empty history; Home Assistant sends a row that says "unavailable", and now the demo has that row too. An outside review of the code found both.
- **The overlap check had a hole.** It compared text with text, passed, and missed a text that touched a bar. Bars, icons, boxes and lines are now in the same list, and the check itself has tests that plant a fault and expect it to be found. The next hole was the clock: the demo always stands on a Wednesday, and on Thursdays the last two column heads read "WedToday".
- **A device described from its name.** The model explained what a device was from how its entity was called. Its model number said something else. Look it up, then write the label.
- **A calendar-month bill.** The first draft of the utilities page added up "this month". Utilities bill from one meter reading to the next, so the page now says "30 days at the last 7 days' rate" and claims nothing more.
- **A white picture.** While this public version was being written, the step that swaps black and white for the panel returned an all-white image, and in a browser everything still looked right, because a browser gets the picture without that step. A test that compares the two caught it before any panel did.

## License

MIT, like the [repository](../../LICENSE). The bundled font is [Inter](https://github.com/rsms/inter) 4.1 under the SIL Open Font License; its text is in [`epaper_home/fonts/OFL.txt`](epaper_home/fonts/OFL.txt). This project is not affiliated with Seeed, ESPHome or Home Assistant.
