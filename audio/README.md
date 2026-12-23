# Construction-Noise Monitor

Months of construction next door and one recurring question: how loud, how
often, and inside or outside working hours? Opinions were plentiful; data was
not. This tool turns camera clips into a noise report: level timelines,
detected noise events, spectrograms, and an hour-bucketed summary that flags
loud minutes outside a permitted-hours window.

![Workflow: camera clips go through ffmpeg audio extraction into a fully local numpy analysis producing a dBFS timeline with events and spectrograms, ending in an hour-bucketed report of loud minutes vs permitted hours](workflow-v3.png)

## Pipeline

```
camera clips (.mp4/.mov/.wav)
  -> ffmpeg           videos: audio track only, mono 16 kHz (local subprocess),
                      piped into memory, never written to a file
                      (16-bit .wav files are read directly, without ffmpeg)
  -> numpy            windowed RMS -> dBFS timeline
                      adaptive event detection (rolling-median baseline,
                      hysteresis, min duration, gap merging)
                      STFT spectrogram, one column per second
                      (which bands the noise fills)
  -> report.md        per-clip table + per-hour table with an
                      outside-permitted-hours column
  -> plots/*.png      level timeline with shaded events over a spectrogram
```

Run:

```bash
python3 noise_monitor.py --input ./clips --out ./report \
    --permitted 08:00-18:00 --weekdays-only
```

Try it without any recordings. The demo generates seeded synthetic clips
(background noise, hammer-impact trains, a saw-band segment) and runs the
full pipeline on them:

```bash
python3 make_synthetic_demo.py
python3 noise_monitor.py --input examples/demo-clips --out examples/report --weekdays-only
```

The [example report](examples/report/report.md) and its plots come from that
synthetic run. The 07:15 clip's hammering lands in the "outside permitted"
column; the 13:00 clip is background only and produces zero events:

![Example: a synthetic 07:15 clip. Two hammer-burst events are shaded on the dBFS level timeline above a spectrogram with one column per second; both bursts show as blocks across all frequencies](examples/report/plots/20260316_071500.wav.png)

## Privacy and safety by design

- **No speech processing, deliberately.** No transcription, no speech-to-text,
  no voice detection. The tool measures noise levels and timing; what anyone
  says is out of scope on purpose. (Whether your camera may record sound at all
  is a separate question that this tool does not settle. California, for one,
  wants everyone's consent before a confidential conversation is recorded.)
- **No recordings kept.** The tool reads the whole sound track of every clip,
  and that can hold voices. So it is read into memory only and no audio file is
  written, not even by a run that fails or is killed halfway.
  `python3 -m unittest discover -s tests` checks this with generated sound.
- **What is kept: `report.md` and one plot per clip.** A plot has one level and
  one averaged spectrum per second. That is meant to be too coarse to get words
  from: in a test, sound rebuilt from such a plot gave a speech recognizer no
  correct word. One test with a computer voice is not a guarantee, and a plot can
  show that somebody was probably talking, and when. The report and the plots also carry your clips' file names, dates and
  times, so look at them before you share them.
- **If a report folder of yours has a `tmp/` folder inside, delete the whole
  report folder.** An earlier version made it: `tmp/` holds the full sound track
  of every video, and the plots of short clips are fine enough to rebuild speech
  from (in a test with a computer voice, two minutes was still short enough).
- **Fully local.** numpy + matplotlib + an ffmpeg subprocess. Zero network
  calls, zero cloud services, zero API keys - there is nothing to configure or
  hardwire.
- **No hardcoded paths or identifying details.** Input and output are CLI
  arguments; the permitted-hours window is a parameter, not a named
  ordinance; nothing in the code names a place or a person.
- Raw clips stay wherever you keep them; the tool reads them and writes only
  derived plots and a markdown report. Nothing is uploaded anywhere.

## Calibration honesty

A camera microphone is uncalibrated, has automatic gain control, and sits
wherever the camera happens to sit. Every level in the report is **relative
dBFS** (decibels below the recording's own full scale), not sound-pressure
dB(A). The report is evidence of *patterns and timing* - "loud events at
07:15, before the permitted window" - not a legal noise measurement. Getting
real dB(A) would take a calibrated meter; this tool does not pretend
otherwise.

The counts have two limits. "Loud" means louder than the clip's own
background, a rolling median over the five minutes before and after. Noise that
fills more than about half of that time, with or without breaks, becomes the
background itself: the plot still shows it, but the report counts few or no
loud minutes. A saw that runs for most of an hour can read as zero. In a short
clip, or near the start or end of a long one, a shorter noise is enough. So
look at the plots before you read a zero as quiet. And an event counts as a
whole in the hour it starts: a saw that runs from 17:58 to 18:02 is not flagged
as outside an 18:00 limit.

## AI-assisted build notes

Claude wrote most of the DSP plumbing (the windowed-RMS timeline, the STFT
spectrogram, the report tables) quickly and correctly. Two things needed a
human: the event detector's first version used a fixed dBFS threshold, which
fired constantly on a clip with a high noise floor and never on a quiet one -
the rolling-median baseline plus hysteresis was the fix. And the framing
discipline - measure noise, never speech - was a design constraint set up
front, not something the model volunteered.
