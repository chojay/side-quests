# Side Quests

Things I build outside work. By day I am a semiconductor process and materials engineer. On evenings and weekends I measure, model and print things, and I write down what worked and what did not. All of it is personal work ([full note](#full-note)).

**First reads:** [a caught API data bug](computational-materials/mp-interface-reactions/README.md), [identical printers that are not](hardware-tools/niimbot-labelmaker/GOTCHAS.md) and [a linter for XPS peak fits](advanced-materials-characterization/xpslint/README.md).

<table>
<tr>
<td width="50%" valign="top">
<a href="applied-ml/listening-panel/"><picture><source media="(min-width: 601px) and (prefers-color-scheme: dark)" srcset="docs/grid/applied-ml-dark.png"><source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/grid/applied-ml-phone-dark.png"><source media="(max-width: 600px)" srcset="docs/grid/applied-ml-phone.png"><img src="docs/grid/applied-ml.png" width="100%" alt="Chart titled Who labels audio better: macro-F1 on 381 clips against price per 1,000 clips for six audio models used as they come. The three frontier models score 0.70 to 0.74, above the band at 0.52 to 0.54 of small models trained on 371 human labels. The three cheaper models score 0.37, 0.53 and 0.62"></picture></a>
<br><a href="applied-ml/"><b>Applied ML</b></a><br>
<a href="applied-ml/listening-panel/">Listening Panel</a>: audio models as labelers, tested against small models trained on human labels.
</td>
<td width="50%" valign="top">
<a href="3d-printing/"><picture><source media="(min-width: 601px) and (prefers-color-scheme: dark)" srcset="docs/grid/3d-printing-dark.jpg"><source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/grid/3d-printing-phone-dark.jpg"><source media="(max-width: 600px)" srcset="docs/grid/3d-printing-phone.jpg"><img src="docs/grid/3d-printing.jpg" width="100%" alt="Render, not a photo, of four parts made by their own scripts: a tall rice-bowl dispenser with a slotted wall, a vent cover with a kumiko lattice, a threaded locking nut and a drain cup"></picture></a>
<br><a href="3d-printing/"><b>3D Printing as Code</b></a><br>
Seventeen builds, from <a href="3d-printing/projects/flush-floor-vent/">floor vents</a> to a <a href="3d-printing/projects/microwave-rice-tower/">rice-bowl dispenser</a>, and two <a href="3d-printing/playbooks/">design playbooks</a>.
</td>
</tr>
<tr></tr>
<tr>
<td width="50%" valign="top">
<a href="computational-materials/band-diagram-kit/"><picture><source media="(min-width: 601px) and (prefers-color-scheme: dark)" srcset="docs/grid/comp-materials-dark.png"><source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/grid/comp-materials-phone-dark.png"><source media="(max-width: 600px)" srcset="docs/grid/comp-materials-phone.png"><img src="docs/grid/comp-materials.png" width="100%" alt="Chart titled Which oxides stop electrons: band gaps of four gate oxides beside silicon, with the 1 eV rule as a dashed line. SiO2 at +3.15 eV and HfO2 at +1.55 eV reach above it and are marked yes; Ta2O5 at +0.30 eV and TiO2 at +0.05 eV stay below it and are marked no"></picture></a>
<br><a href="computational-materials/"><b>Computational Materials</b></a><br>
<a href="computational-materials/band-diagram-kit/">Band diagrams</a>, <a href="computational-materials/mp-interface-reactions/">which films react with silicon</a>, and <a href="computational-materials/pysrim-sputtering/">where ions stop</a> in a coating.
</td>
<td width="50%" valign="top">
<a href="hardware-tools/epaper-home-screen/"><picture><source media="(max-width: 600px)" srcset="docs/grid/epaper-running-phone.png"><img src="docs/grid/epaper-running.png" width="100%" alt="One page of the e-paper home screen in black and white, drawn from invented demo data: a dishwasher at 30 percent and a robot vacuum at 62 percent under Running now, three appliances that are done, and a to-do list with three lines"></picture></a>
<br><a href="hardware-tools/"><b>Hardware Tools</b></a><br>
An <a href="hardware-tools/epaper-home-screen/">e-paper home screen</a>, here with invented data, and <a href="hardware-tools/niimbot-labelmaker/">batch label printing</a> from a Mac.
</td>
</tr>
<tr></tr>
<tr>
<td width="50%" valign="top">
<a href="ai-tooling/email-send-guard/"><picture><source media="(max-width: 600px)" srcset="docs/grid/ai-tooling-phone.png"><img src="docs/grid/ai-tooling.png" width="100%" alt="Answers of the email send guard to three shell commands under the title May the agent run this: a Gmail send with the draft flag is allowed, the same send without it is blocked and the reason is printed, and a git commit whose message says send report is allowed"></picture></a>
<br><a href="ai-tooling/"><b>AI Tooling</b></a><br>
An <a href="ai-tooling/email-send-guard/">email send guard</a> and a <a href="ai-tooling/heavy-job-queue/">job queue</a> for coding agents; a <a href="ai-tooling/zotero-claude-assistant/">Zotero plugin</a> and an <a href="ai-tooling/ollama-paper-summarizer/">offline summarizer</a> for papers.
</td>
<td width="50%" valign="top">
<a href="advanced-materials-characterization/xpslint/"><picture><source media="(min-width: 601px) and (prefers-color-scheme: dark)" srcset="docs/grid/characterization-dark.png"><source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/grid/characterization-phone-dark.png"><source media="(max-width: 600px)" srcset="docs/grid/characterization-phone.png"><img src="docs/grid/characterization.png" width="100%" alt="Three findings of xpslint on a deliberately flawed, synthetic peak fit with areas 585 and 1000. Fail: area ratio 1.71, not 2.00. Cannot-check: width, no instrument data. Prompt: state the energy basis"></picture></a>
<br><a href="advanced-materials-characterization/"><b>Advanced Materials Characterization</b></a><br>
<a href="advanced-materials-characterization/xpslint/">xpslint</a> audits XPS peak fits, plus tools for <a href="advanced-materials-characterization/eis-drt-toolkit/">impedance spectra</a> and <a href="advanced-materials-characterization/sem-super-resolution/">SEM images</a>.
</td>
</tr>
<tr></tr>
<tr>
<td width="50%" valign="top">
<a href="espresso-gaggiuino/case-studies/2026-06-03-Machine-Drift-Analysis.md"><picture><source media="(min-width: 601px) and (prefers-color-scheme: dark)" srcset="docs/grid/espresso-dark.png"><source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/grid/espresso-phone-dark.png"><source media="(max-width: 600px)" srcset="docs/grid/espresso-phone.png"><img src="docs/grid/espresso.png" width="100%" alt="Chart titled Slower to 3 bar after shot 600: median seconds to reach 3 bar on the Londinium profile, in seven groups of shot IDs from 1-99 to 600-649. It stays between 3.5 and 4.0 seconds, then jumps from 3.5 to 5.0 seconds in the last group"></picture></a>
<br><a href="espresso-gaggiuino/"><b>Espresso</b></a><br>
An open-source machine mod run as a data project: 639 valid shots of 650, and the <a href="espresso-gaggiuino/case-studies/2026-06-03-Machine-Drift-Analysis.md">drift</a> they caught.
</td>
<td width="50%" valign="top">
<a href="audio/"><picture><source media="(max-width: 600px)" srcset="docs/grid/audio-phone.png"><img src="docs/grid/audio.png" width="100%" alt="Sound level above a spectrogram of a synthetic demo clip, with the three detected events shaded and named: two short hammer bursts and one long saw segment"></picture></a>
<br><a href="audio/"><b>Audio</b></a><br>
How loud is the construction next door, and when? It keeps noise levels, no recordings.
</td>
</tr>
<tr></tr>
<tr>
<td width="50%" valign="top">
<a href="medical-imaging/dicom-mri-toolkit/"><picture><source media="(max-width: 600px)" srcset="docs/grid/medical-imaging-phone.png"><img src="docs/grid/medical-imaging.png" width="100%" alt="Axial, coronal and sagittal MRI slices of the public MNI152 brain template, with a cross on the same point in all three planes. Not patient data"></picture></a>
<br><a href="medical-imaging/"><b>Medical Imaging</b></a><br>
Published methods worked through in code, such as a <a href="medical-imaging/dicom-mri-toolkit/">DICOM MRI toolkit</a>.
</td>
<td width="50%" valign="top">
<a href="claude-skills/academic-svg/"><picture><source media="(min-width: 601px) and (prefers-color-scheme: dark)" srcset="docs/grid/claude-skills-dark.png"><source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/grid/claude-skills-phone-dark.png"><source media="(max-width: 600px)" srcset="docs/grid/claude-skills-phone.png"><img src="docs/grid/claude-skills.png" width="100%" alt="Figure from the academic-svg skill: cross-section of a transistor with n+ source and drain in a p-type silicon substrate and a gate stack of SiO2, HfO2, TiN and tungsten between Si3N4 spacers"></picture></a>
<br><a href="claude-skills/"><b>Claude Code Skills</b></a><br>
Nine working skills, from <a href="claude-skills/3dp-skill/">parametric CAD</a> to <a href="claude-skills/arxiv-pdf/">arXiv PDFs</a> with checked citations.
</td>
</tr>
</table>

## Start here

**New: [Listening Panel](applied-ml/listening-panel/) and the [e-paper home screen](hardware-tools/epaper-home-screen/).** The first tests whether audio models can stand in for human labelers; three of its five pre-registered hypotheses failed, and the write-up says which. The second draws five black-and-white pages of home data, and one command shows them all with invented data.

**The three first reads** carry the flavor: the [caught-and-fixed API data bug](computational-materials/mp-interface-reactions/README.md) in the materials screening, the NIIMBOT driver's [GOTCHAS.md](hardware-tools/niimbot-labelmaker/GOTCHAS.md) (identical printers, different firmware dialects), and [xpslint](advanced-materials-characterization/xpslint/README.md), a linter that audits a finished XPS peak fit and keeps derivable physics, instrument-specific measurements, and convention in three separate tiers.

Everything here shares three habits:

1. **Code over artifacts.** Parts, pipelines, and reports are all regenerable from scripts. No orphaned binaries; no personal data ships with this repo, ever.
2. **Validation as a first-class step.** Watertight checks and containment truth tables for printed parts, synthetic-data test suites for pipelines, adversarial review passes for research documents.
3. **Calibrated AI-assist notes.** All of this was built with Claude in the loop. Each project documents concretely what AI acceleration bought and where it confidently failed, because both halves are the interesting part.

> <a id="full-note"></a>I'm a process and materials engineer by day, but everything in this repository is a personal, nights-and-weekends project. The materials-science, chemistry, and physics explorations here are pursued purely out of curiosity, on my own time and with my own equipment. Most of their methods come from my Ph.D. dissertation work or are standard, published methods of the field. They use only publicly available data and free or open source codes, and they produce only self-generated results. None of this work was done for an employer or with an employer's data, systems or equipment.

## The projects

### [Applied ML](applied-ml/)

Audio-language models can listen now, which makes them tempting as labelers. [Listening Panel](applied-ml/listening-panel/) measures how far that goes on one hard, fine-grained task from AudioSet, five vocal classes in 10-second clips (babbling, crying, laughter, child speech, none), and it is built the way an applied-ML team would build it: an [evaluation plan](applied-ml/listening-panel/EVAL_PLAN.md) with decision rules frozen before any result and a change log for every later choice, prompt tuning on a dev split only, deaf controls on silence and noise, bootstrap intervals and paired tests on every comparison, and cost and latency next to quality. Three frontier models used zero-shot beat every small model trained on 371 human labels by at least 0.16 macro-F1, the reverse of the plan's first hypothesis. A probe trained on their majority-vote labels then scored as well as the probe trained on human labels; the catch, visible only per class, is that every such student nearly loses the class its teachers find hardest. The README also explains why RLHF is the wrong tool for a five-label classifier and what fits instead.

### [3D Printing as Code](3d-printing/)

Every part is a Python or OpenSCAD program; every STL is reproducible by running a script. Seventeen curated builds from a workshop of about 30, printed on a [Bambu Lab H2D](https://bambulab.com/en/h2d): a six-version rice-bowl gravity dispenser, a flush floor register whose safety constraint is an `assert` (and its wet-room and maximum-airflow descendants), a print-in-place sliding-damper register whose slider is collision-swept across its full travel, a 90-degree louver diverter designed by free-area arithmetic, a kumiko-lattice vent cover split for the bed with real joinery, and a multi-start replacement thread nut bracketed by an overnight eight-ring test matrix. Start with the [parametric design gotchas playbook](3d-printing/playbooks/parametric-design-gotchas.md): cross-project design rules, each traceable to a printed mistake.

### [Computational Materials](computational-materials/)

A [Materials Project interface-reaction tool](computational-materials/mp-interface-reactions/) that walks pseudo-binary mixing lines for reaction-energy kinks, MP-website style. The demo reproduces the classic gate-dielectric screening from open data: Ta2O5 decomposes against silicon into silicides + SiO2 (why it lost the high-k race) while HfO2 and Si3N4 sit at exactly 0.00 eV/atom (why they get to touch silicon). The companion study runs silicon against 18 fab gases - Bosch etch, chamber cleans, MEMS release - at 0 K and at 300 K via a SISSO-Gibbs mode, measuring exactly when the 0 K ranking stops being trustworthy and flagging where the 300 K mode itself deserves skepticism. Also documents a silently changed API default (mixed GGA/R2SCAN hull) that was corrupting results until a literature cross-check caught it.

The second tool, [pySRIM](computational-materials/pysrim-sputtering/), wraps [SRIM/TRIM](http://www.srim.org/) - the standard ion-transport Monte-Carlo, normally a click-heavy Windows GUI - so it runs headless in Docker (Wine + xvfb, `--platform linux/amd64` on Apple Silicon) across a whole parameter grid. It sputters an optical thin-film stack - low-index SiO2, high-index TiO2, and the ITO transparent conductor - and returns projected range, straggle, vacancy/damage profiles, sputter yield, and energy partitioning. The honest-notes section is the point: it says where SRIM is trustworthy (range, damage) and where it is not (absolute low-energy sputter yields), and documents the import-time monkey-patch that keeps a decade-old package alive on modern PyYAML.

The third tool, a [band-diagram kit](computational-materials/band-diagram-kit/), draws the figure every interface paper hand-draws in a vector editor: vacuum-referenced band alignment and the bent-band heterojunction at equilibrium, built from a three-line Anderson-rule construction instead of freehand. Its self-consistency invariant (the interface discontinuity must equal the electron-affinity difference, independent of doping) exists because hand-drawn versions routinely double-count the offset - and it flagged the kit's own first draft. Demos are all textbook semiconductor cases from published numbers: n-GaAs / N-AlGaAs (the modulation-doping electron transfer), Robertson's greater-than-1-eV gate-oxide offset rule (where Ta2O5 fails on band offsets just as it fails on thermodynamics one project over), and a screening-length calculator that knows when its own continuum formulas stop applying.

### [Hardware Tools](hardware-tools/)

[Batch label printing](hardware-tools/niimbot-labelmaker/) for the [NIIMBOT D110](https://www.niimbot.com/us/hardware/detail?productCode=HPC250801095736000004), which ships with no computer software at all - phone app only, one label at a time. I liked the printer itself, but tapping labels out one at a time on a phone was never going to knock out the weekend chores: a week of food containers, a whole-pantry reorganization. This CLI takes a text file and prints the entire stack over one BLE connection. Under it sits a reverse-engineered protocol driver whose best story is in its GOTCHAS file: visually identical printers ship with different firmware dialects, and the `_M` variant returns byte-perfect success traces while printing blanks. Folder-licensed GPL-3.0 because one upstream protocol source is GPL - the one corner of the repo where the code is not MIT, labeled as such.

The [e-paper home screen](hardware-tools/epaper-home-screen/) answers in passing what otherwise takes a phone and three taps: what is running and when it is done, what needs a hand, how long each heater ran this week. A small Python server turns [Home Assistant](https://www.home-assistant.io/) data into five black-and-white pages of 800 x 480 pixels; the ESPHome firmware on the 7.5-inch panel knows nothing about pages: it wakes, downloads one picture, shows it, asks how long to sleep, and sleeps, so a new layout never needs a new flash. The work was less about getting data onto a panel than about a page that is read correctly in two seconds: every test was green when a first-time reader found eight things to misread, and the fixes became the project's rules for glanceable charts. One command draws every page from an invented household, with no Home Assistant and no panel, and the README says what has not run on real hardware yet.

### [AI Tooling](ai-tooling/)

A [Zotero 7 plugin](ai-tooling/zotero-claude-assistant/) that answers questions about your own paper library from inside [Zotero](https://www.zotero.org/): a section-aware BM25 index and a quantized ONNX embedding model (e5-base-v2, 768-dim, running in a ChromeWorker via Transformers.js) retrieve on-device, Reciprocal Rank Fusion merges the rankings, and only the most relevant passages go to the Claude API. Papers never leave the machine at index time. The published 2.2.0 docs claimed more than its code did: its embedder never loaded, so hybrid search ran keyword-only; its "fully local" claim missed an ONNX Runtime CDN default for the wasm files (runtime code, not paper text); and its `[Source N]` numbers did not match the source list. 2.3.0 fixes all three in code (neither 2.3.0 nor the current 2.4.0 has run in Zotero with the real weights), and the plugin README says how an audit found them. TypeScript and esbuild; the build refuses to package an .xpi without the model weights unless you ask for a keyword-only build on purpose. Has an [ARCHITECTURE.md](ai-tooling/zotero-claude-assistant/ARCHITECTURE.md) with dataflow diagrams.

The offline sibling in this section, an [Ollama paper summarizer](ai-tooling/ollama-paper-summarizer/), takes the opposite tradeoff: it batch-summarizes a whole PDF library into structured Markdown with a local [Ollama](https://ollama.com/) model - nothing sent anywhere, no API key - so the summaries become a greppable idea bank an Obsidian similarity plugin surfaces while you write. A carefully constrained prompt keeps every note the same shape instead of a random abstract. Its README carries a correction: the v1 script never set a context length, so long papers were most likely cut without notice and the v1 notes are withdrawn; the current script sets `num_ctx` on every call and checks what the server consumed.

The [heavy job queue](ai-tooling/heavy-job-queue/) exists because two subagents of one Claude Code session once started memory-heavy model jobs in parallel on one 64 GB Mac, and it kernel-panicked. The guard already in place watched resident memory; one GPU model process showed under 1 GB of it while its real footprint was over 26 GB. The queue admits one job at a time by free memory, caps each job's whole process tree on `phys_footprint`, and remembers each job's peak for the next run; a Claude Code hook points agents at it, and it is honest that the hook is a nudge and the cap is the limit.

An [email send guard](ai-tooling/email-send-guard/) came out of an agent sending emails that were meant to stay drafts, although a written rule said to confirm first. It is a Claude Code hook that reads each shell command before it runs: a small scanner handles the quoting shlex does not (mid-line comments, heredoc ends, `$'...'`, brace lists, arithmetic), then each segment is checked for Gmail CLI sends without `--draft`, raw mail commands, SMTP and mail-API calls, and mail code handed to an interpreter or a nested shell. Two red-team rounds and a self-review against its own drafts produced 188 bypass test rows: 106 from round 1 (102 command shapes that passed the first draft, plus 4 rows that pin holes a self-review found in the new scanner's own first version) and 82 from round 2 (29 new bypass shapes and their variants, each of which passed the round-1 version). The round-1 bypasses were mostly in quoting rather than in the send checks. The README is explicit that it is a tripwire, not a sandbox, and lists what a text check cannot see.

### [Advanced Materials Characterization](advanced-materials-characterization/)

Three example projects that look harder at a material, all running on bundled synthetic data so nothing real ships. A [SEM super-resolution tool](advanced-materials-characterization/sem-super-resolution/) batch-upscales grayscale electron-microscopy images on Apple Silicon, putting a five-model deep-learning zoo (Real-ESRGAN, SwinIR, HAT, Swin2SR, BSRGAN) next to a classical Lanczos baseline so you can decide per image whether the transformer actually resolves detail or just costs 100x more compute to look the same. Its companion, an [EIS/DRT toolkit](advanced-materials-characterization/eis-drt-toolkit/), deconvolves an electrochemical impedance spectrum into a Distribution of Relaxation Times: one blurry Nyquist arc becomes a comb of peaks along a timescale axis, so you can count how many processes are actually hiding in it. It ships headless (pyimpspec TR-RBF, CSV out) and as a Streamlit slider app, and validates itself on a synthetic Randles + two-ZARC spectrum with known time constants rather than asserting an answer. The SEM and DRT tools both document the same class of AI-assist failure caught in review: a missing import that would crash on the first run, and prototypes that hardcode a local absolute data path.

The third takes aim at a methods problem rather than an instrument. XPS peak fitting is routinely called black magic, and [xpslint](advanced-materials-characterization/xpslint/) argues the cause is specific: three epistemically different kinds of claim get written in one voice. "The Si 2p doublet has a 2:1 area ratio" is quantum mechanics; "80:20 Gaussian-Lorentzian" is a software default that became a citation; and the Shirley background is an admitted non-physical approximation that has been shown to return wrong component areas *while passing* the residual and Abbe-criterion tests you would use to check it. So the linter sorts its rules into three tiers and enforces them differently: derivable physics, when it can be checked, is an unconditional error that configuration cannot downgrade, instrument-specific quantities report **`cannot-check`** when the metadata was never declared, and conventions only ever prompt you to state your basis. `cannot-check` is the point, and it makes coverage rather than error count the headline number: how much of this fit is even checkable from what was reported. It validates itself with a synthetic forward model whose widths are derived, not hardcoded, so the negative control cannot drift away from the rule it tests. Its AI-assist lesson is the sharpest of the three: a config parser that iterated a string's characters instead of a list would have failed open, disabling nothing while reporting success. `mypy --strict` caught it, but the first fix only skipped the bad value and so still failed open. Now a config value of the wrong shape, an unknown rule code or a malformed fit file exits 2 with a one-line error, and a test pins each case.

### [Espresso: Gaggiuino Build Research](espresso-gaggiuino/)

Replaced the controls of a [Gaggia Classic Evo Pro](https://www.gaggia-na.com/products/gaggia-classic-pro) with the open-source [Gaggiuino](https://gaggiuino.github.io/) controller (STM32 + ESP32, pressure/flow profiling, PID), then treated eight months of daily use as a data project: a 639-shot telemetry corpus pulled from the machine's HTTP API, a drift analysis that caught the machine slowing down late in that history, with a tired OPV spring or a leaking OPV as the leading suspect (not yet confirmed), and troubleshooting docs structured as differential diagnoses with explicit priors. Safety claims were checked against the firmware source, not forum consensus.

### [Audio: Construction-Noise Monitor](audio/)

Prolonged construction next door raised one question that opinions could not settle: how loud, how often, and inside or outside working hours? A [noise monitor](audio/) answers it with data. It reads the audio track of camera clips (ffmpeg), builds a windowed dBFS level timeline, detects noise events against a rolling-median baseline with hysteresis, renders spectrograms, and produces an hour-bucketed report flagging loud minutes outside a permitted-hours window. It is fully local (numpy, no cloud, no API keys) and has **no speech step at all**: it keeps noise levels, event times and plots, and no recordings. A clip's sound track is read into memory only, never written to a file. Levels are honest relative dBFS from an uncalibrated camera microphone, not dB(A). Ships with a seeded synthetic demo so it runs without any recording.

### [Medical Imaging](medical-imaging/)

Two side quests that work through published imaging methods from first principles. Neither ships any real imaging or reports (each carries one explicitly labeled synthetic or public-template example), and neither is remotely a medical device.

- **[GMA video pipeline](medical-imaging/gma-video-pipeline/)**: how much of the published General Movements Assessment a 2D pose model can reproduce: segmentation masks (SAM 3 run deliberately on the Apple Silicon GPU through PyTorch's Metal/MPS backend, via a five-patch compatibility shim), pose keypoints, kinematic features from the published GMA computer-vision literature, and a deliberately honest proxy score that reports what it cannot see as NOT_COMPUTABLE rather than guessing. Its examples are a synthetic run.
- **[DICOM MRI toolkit](medical-imaging/dicom-mri-toolkit/)**: from DICOM study exports to an interactive 3D reconstruction: series matching by pulse parameters, normalized difference maps between matched series, spline-curvature shape analysis, five-sequence cross-validation, and a self-contained clickable HTML report.

Each has an `ARCHITECTURE.md` with system diagrams.

### [Claude Code Skills](claude-skills/)

Nine of the skills that automate the rest of this repo, published as adaptable public copies: the parametric-CAD skill that built the 3d-printing section, hybrid Zotero retrieval, deep-research orchestration into Obsidian, YouTube transcript tooling, arXiv-style PDF generation, and a coupon tester whose guardrails (never purchase, never touch payment fields) are the interesting part. Skills with private local dependencies declare them honestly in marked adaptation notes.

The [arxiv-pdf](claude-skills/arxiv-pdf/) skill is where a citation-error lesson (an adversarial review pass found ten citation and framing errors in a research document) got turned into tooling. It implements the citation-relevant parts of Google Research's [Science One framework](https://research.google/blog/science-one-framework-a-verifiable-autonomous-research-framework-via-chain-of-evidence/) ([arXiv:2605.26340](https://arxiv.org/abs/2605.26340)), which separates two questions that are easy to conflate: does this reference exist, and does that paper actually say what the sentence citing it claims. The first is answered by resolving every entry against five academic APIs by DOI, arXiv ID, and title, with retracted papers and identifier-free entries treated as failures rather than skips. The second is answered by requiring a verbatim quote to occur in the source PDF, which needs no model at all - a fabricated supporting quote cannot survive a fuzzy match against the real text. The same tiering instinct that runs through this repo shows up here: `QUOTE-UNCHECKED` exists because absence from an abstract proves nothing about a paper body, and a check that could not run is not a check that passed.

## How this was built

Nearly everything here was pair-built with Claude Code. The per-project "AI-assisted build notes" sections are deliberately specific: the validation harnesses that AI made fast, and also the cross-sequence alignment approach that was confidently wrong and took two rewrites, the fillet that no-opped five versions, and the materials-screening hull-swap bug a human caught by distrusting a number off by an order of magnitude. The stable division of labor across every section: AI writes geometry, plumbing, and checks; the human owns physical judgment, spatial semantics, and looking at the picture.

## License

MIT for all code (see [LICENSE](LICENSE)), with one labeled exception: [hardware-tools/niimbot-labelmaker/](hardware-tools/niimbot-labelmaker/) is GPL-3.0 because part of its protocol knowledge derives from a GPL-3.0 upstream. The Inter font bundled with the [e-paper home screen](hardware-tools/epaper-home-screen/) is under the SIL Open Font License. The brain slices on this page and in the DICOM MRI toolkit show the ICBM 152 (MNI152) template: Copyright (C) 1993-2004 Louis Collins, McConnell Brain Imaging Centre, Montreal Neurological Institute, McGill University, used under [this notice](medical-imaging/dicom-mri-toolkit/README.md#template-notice). Documentation and research notes may be quoted with attribution. One 3D printing project adapts a community concept and credits it in its README.
