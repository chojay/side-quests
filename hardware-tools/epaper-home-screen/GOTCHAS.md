# GOTCHAS - an e-paper home screen drawn from Home Assistant

Problems found while building this or while testing it on made-up data, as Symptom / Cause / Fix. The entries describe
mechanisms, not a real household. Two problems were avoided rather than met and say so. Where a test holds the fix in place,
it is named.

## 0. The lesson that generalizes
- Symptom: every test was green, and a first-time reader found eight things to misread: a chart without units, two
  charts on one page with different time axes, a heater shown as heating while it only waited, and more of that kind.
- Cause: tests check what somebody thought of. "No overlap, right numbers" says nothing about whether the picture
  means the same thing to a person who did not draw it.
- Fix: give each page to somebody who has never seen it and ask what it says. Then turn the misreadings into rules
  that hold for every page (they are listed in the README), not into patches for one page.

---

# Data that looks right and is not

## 1. The dishwasher is done an hour or more too early
- Symptom: for the first part of a cycle the "done at" time is far too early, by a whole number of hours.
- Cause: the integration's end-time sensor had lost its hours at first. The value is a valid timestamp, so nothing
  complains.
- Fix: compute start + stated program length, and use the reported end only when it agrees to within 30 minutes. A machine
  that states no length has nothing else, so its reported end is used as it is. The demo's dishwasher has the fault built in.
- Trap: the check needs the start. A later change hid the start after a long silence (entry 5), and the wrong end time was back,
  because it was the only one left. A machine with a known length and an unknown start now gets no end time.
- Tests: `test_reported_end_that_lost_its_hours_is_not_used`, `test_reported_end_without_a_known_start_is_not_used`.

## 2. A heater "heats" all evening
- Symptom: the page says a unit is heating, for hours, while the room sits at its setpoint.
- Cause: in Home Assistant the *state* of a climate entity is its mode ("heat" means that it is allowed to heat).
  Whether it heats right now is in the attribute `hvac_action`.
- Fix: read `hvac_action`, and call the waiting state IDLE. A device without that attribute gets ON, and `--` for its
  hours: an early version of this code counted "on" as zero hours and printed "Not Used" for a unit that ran all week. An
  action in a word that the code does not know is treated the same way.
- Second trap: for history you then need the attributes. That means no `no_attributes`, `significant_changes_only=0`,
  and `last_updated` as the time of each row, because `last_changed` moves only when the mode changes.
- Tests: `test_climate_history_follows_the_action_not_the_mode`, `test_on_without_an_action_is_not_zero_hours`,
  `test_waiting_is_not_heating`.

## 3. A lock may not say when it will lock itself
- Symptom: an integration can offer "locked" and "unlocked" and nothing about an auto-lock setting. The page then cannot
  tell a door that will take care of itself from one that needs a person.
- Cause: the setting is not exposed.
- Fix: learn it. A timer leaves many unlocked spells of the same length in the history. The code asks for at least six
  such spells, making up at least half of all of them.
- Trap: any regular habit also gives spells of one length, only longer. A timer is short, so spells over 3 hours do not
  count.
- Second trap: some integrations report "locking" and "unlocking" on the way, and then no spell goes directly from
  "unlocked" to "locked". Those two states are left out before anything is measured.
- Tests: `test_a_daily_schedule_is_not_a_long_timer`, `test_locking_and_unlocking_are_only_on_the_way`.

## 4. "Auto-Lock Is Late" for a door that is not late
- Symptom: a false warning, black row and all.
- Cause: the long history is a big read, so it runs only every few hours. If a door relocks and is unlocked again between
  two such reads, the live state says "unlocked", the old history says "for a long time", and the page adds the two.
- Fix: read a long history rarely and a short one on every refresh, and join them. If both reads fail while the states
  still arrive, a `last_changed` that is newer than the last history read counts as the start.
- Tests: `test_a_relock_between_two_long_reads_is_seen`, `test_a_change_after_the_last_history_read_counts`.

## 5. Everything changed one minute ago
- Symptom: after a Home Assistant restart, every "since" is the time of the restart.
- Cause: `last_changed` starts again when entities come back from "unavailable".
- Fix: take "since" from the history, skipping the gap: unlocked, unavailable, unlocked is one spell.
- Trap: that is right for a restart of a minute, not for a device that was silent for two days. The door may have been locked
  and unlocked again in between, and a wash cycle may have ended. After a gap of more than 30 minutes the page no longer says
  when the present state began, an end that fell into the gap gets no time, and a lock's timer counts from the moment the lock
  was heard again. The gap begins when the device went silent, also if the last good history read was made in the middle of it.
- Second trap: a restart after the last good history read. Only `last_changed` knows about it, and it cannot tell a restart from
  a relock. An auto-lock counts from it (entry 4), but the page does not print it as "Since".
- Tests: `test_since_survives_a_home_assistant_restart`, `test_a_long_silence_is_not_a_late_lock`,
  `test_a_long_silence_hides_the_start_and_the_end`, `test_a_silence_that_ends_after_the_last_history_read`,
  `test_a_lock_heard_again_after_the_last_history_read`, `test_a_restart_after_the_last_history_read`.

## 6. A door reads "Locked" and nobody knows how old that is
- Symptom: the server keeps drawing happily after Home Assistant is gone.
- Cause: a cache that answers when the source is dead is the whole point of a cache.
- Fix: states carry the time of their read, and the header prints that time, not the time of the drawing. Past 20 minutes
  they count as unknown on every page, and the footer says "No Fresh Home Data". The climate history has its own age: when
  only that read fails, the page says "Old: Hours to May 14" and leaves out the day on which it broke off.
- Second trap: the first version printed the right time only while the data was fresh. Past the limit it went back to the
  time of the drawing, so a page full of "--" claimed to be "as of" a minute ago. Now it says "last read 5:40 pm", with the
  day if that was not today, or "No Reading Yet".
- Tests: `test_old_states_are_unknown_not_locked`, `test_as_of_is_the_time_of_the_data`,
  `test_old_states_keep_the_time_of_their_read`, `test_old_climate_history_is_marked_and_its_last_day_left_out`.

## 7. The history starts at the wrong hour
- Symptom: the history window is shifted by your distance from UTC.
- Cause: the history API reads a time without an offset as Home Assistant's local time.
- Fix: always send the offset (`+00:00`), and percent-encode it, or the plus sign arrives as a space.
- Test: `test_history_times_carry_an_offset`.

## 8. A meter jumps
- Symptom: the daily bars read 1, 2, 1, 1, 0 while the use hardly changes.
- Cause: the meter counts whole units. A day gets the steps that happened to fall into it.
- Fix: none in the data. The page prints the reason in its footer (`whole_steps` in the config), and the 7-day average
  next to the bars is the number to read.

## 9. A bill for a month that no bill has
- Symptom: "this month so far" never matches a bill.
- Cause: utilities bill from one meter reading to the next, not from the first of the month.
- Fix: do not claim a month. The page says "30 days at the last 7 days' rate" and rounds to ten dollars. A meter whose
  feed has died, or which has no value for one of the last seven days, is named and left out of the sum.
- Test: `test_a_short_meter_file_names_its_real_period`.

## 10. A heating bill that is too low
- Symptom: the total for the day is a few dollars short, or is $0.00.
- Cause: a price under the wrong name (`heating`, which is Home Assistant's word, instead of `heat`), or no price at all. A
  sum has no way to show what it does not contain.
- Fix: an unknown name in `cost_per_hour` stops the program, a unit that ran without a price is named after "Without", and
  with no price at all there is no total.
- Tests: `test_mistakes_are_named`, `test_the_total_names_what_it_leaves_out`.

## 11. A zero that means "nobody knows"
- Symptom: a heater that was offline all week shows "Not Used", seven bars of "0 h" and a cost of $0.00. A meter with one
  reading from yesterday and one from seven weeks ago shows a "7-Day Avg.", a "30-Day Avg." and a bill.
- Cause: a sum over nothing is 0, and an average over one value is that value. The hours were added up without asking for how
  long the heater had been heard of. The average counted the days since the first reading, not the days that have one.
- Fix: count what is there. A day has hours only if the unit was silent for at most 2 % of it, an average prints the number of
  days that have a value, and a rate needs all seven. If the long history read keeps failing, the hole between it and the
  short one is marked as silence, and is not filled with the last state before it.
- Why the demo did not show it: its silent heater had an empty history, which was handled. Home Assistant sends a row that says
  "unavailable". Test data must have the form of the real source.
- Tests: `test_a_silent_device_has_no_hours`, `test_a_silent_heater_shows_no_hours_and_no_cost`, `test_one_reading_is_not_a_week`,
  `test_a_missing_day_is_not_a_zero`, `test_two_reads_that_do_not_meet_leave_a_hole`.

---

# The panel

## 12. Black and white come out swapped
- Symptom: the picture is perfect in a browser and a negative on the panel.
- Cause: in ESPHome the decoded 1-bit image counts a white pixel as "on", and this display driver paints "on" as black
  ink.
- Fix: the server turns the picture over for `/device/screen.png` only (`panel_inverts`). Doing it there keeps the
  firmware free of anything about the picture, and the browser still shows what the panel shows.

## 13. The turned-over picture was all white
- Symptom: none in the browser. The bytes for the panel were one single color.
- Cause: a Pillow image of mode "1" that is made with `Image.new("1", size, 1)` holds white as the value 1, not 255.
  `ImageChops.invert` computes 255 - v, so black became 255, white became 254, and both are white.
- Fix: convert to mode "L" first, which makes white 255, then invert, then go back to "1".
- Test: `test_panel_bytes_are_the_picture_turned_over`.

## 14. A button press does not wake the panel
- Symptom: the buttons work while the panel is awake and do nothing in deep sleep.
- Cause: the buttons have no resistors of their own, and the chip switches its internal pull-ups off in deep sleep. The
  pins float.
- Fix: keep the RTC peripherals powered and set the pull-ups through the RTC GPIO functions at every boot (the
  `on_boot` block of the firmware).

## 15. The button shows the page that is already there
- Symptom: after a server restart, the first press of "next page" draws the same page again.
- Cause: the page state was only in memory. The panel showed page 2, the restarted server believed page 1.
- Fix: write the state to disk at every request of the panel.
- Test: `test_a_restart_keeps_the_place`.

## 16. Looking at the page changes the page
- Symptom to expect: a look from a phone moves the rotation, and the panel skips a page.
- Cause: one address for everybody.
- Fix: two sets of addresses. `/device/...` moves the state, `/pages/...` does not. Avoided, not suffered.
- Test: `test_looking_moves_nothing`.

## 17. The download failed
- Symptom: Wi-Fi or server gone at the moment the panel wakes.
- Fix: do nothing visible. E-paper keeps the old picture without power, so the firmware logs the failure and tries again
  five minutes later. Only the "as of" time in the header tells a reader that the picture is old. A page that
  the *server* cannot draw is different: that one is drawn as "This Page Could Not Be Drawn", because an old picture
  would hide a bug.

---

# Drawing

## 18. The overlap test passed and a label touched a bar
- Symptom: a number sits on the end of a bar, with a green test.
- Cause: the test recorded texts and compared texts with texts.
- Fix: the canvas records everything it draws: texts, bars, icons, boxes, lines. A text must stay two pixels away from a
  bar, and from a box unless it lies completely inside it, and two texts side by side need the width of a space.
- And test the test: `TheCheckItself` plants faults and expects each one to be found. Two were added after the check had
  missed them: a text across the frame of a white tag, and a text that got no room at all. That one was not drawn, so it
  overlapped nothing and the test was green.

## 19. The same text has two widths on two computers
- Symptom to expect: a layout that fits on one machine and overlaps on another.
- Cause: Pillow has two text engines. It uses Raqm where that library is present and its basic one elsewhere, and only
  Raqm applies the kerning in fonts like Inter.
- Fix: ask for the basic engine and bundle the font. Avoided, not suffered.

## 20. A page without data still made statements
- Symptom: with no data at all, the footer named a date for the "Newest Meter Data", the appliances stood under "NOT
  RUNNING", and every battery of the demo was "Offline" in black, as if nineteen devices had died.
- Cause: each of these words was a fallback for one missing value. All values missing is a different fact: the
  devices may be fine, and it is the reader who is blind.
- Fix: no data has its own words. It was found by looking at the no-data pictures; no test had asked. One asks now:
  `test_no_data_claims_nothing`.
- The harder half came later: Home Assistant answers, but one device is silent. The headlines still said "No Door Needs
  You" and "Air Is Fine". Now they are printed only when every reading behind them exists:
  `test_an_all_clear_needs_every_reading`.
- More of the same kind turned up in a search for it: "Nothing Is Running" above five silent machines, "Open a Window" with an
  outdoor sensor that is silent, "All Done" in a config that watches nothing, and "No Door Needs You" above a door that reads
  "Open". An outside review found one that the search had missed: a silent machine counted as idle when the history knew the end
  of its last cycle. Tests: `test_silent_appliances_are_not_idle`, `test_a_silent_appliance_with_an_earlier_end_is_not_idle_either`, `test_no_open_window_without_a_word_about_the_outdoor_air`,
  `test_nothing_is_said_about_things_that_are_not_there`, `test_unknown_and_jammed`.

## 21. One bad row, no picture
- Symptom: a meter file with a half-written last line, and the panel got no answer at all. In a browser every page
  "could not be drawn", also the doors.
- Cause: a request builds one snapshot for all pages, and that step stood outside the code that catches a failure.
- Fix: a bad row is logged and its day left out, because the other rows of that day would add up to a cheap one. A mistake in
  the config stops the program at the start, and whatever is left still gives the panel a picture and a sleep time.
- Tests: `test_a_half_written_row_and_a_zero_byte`, `test_a_day_with_an_unreadable_row_is_left_out`, `test_mistakes_are_named`,
  `test_the_panel_always_gets_a_picture_and_a_sleep_time`.

## 22. Right on Wednesday, "WedToday" on Thursday
- Symptom: on some weekdays the last two heads over a chart read as one word.
- Cause: the texts did not overlap, there was only no space between them. The clock of the demo is fixed, so that two runs
  give the same bytes, and that also means that every picture and every test saw the same weekday.
- Fix: "Today" has a line of its own above the weekday, and a test draws seven days in a row, late in December, where every
  date has two digits on both sides of the slash.
- Test: `test_every_weekday_and_two_digit_dates`.
