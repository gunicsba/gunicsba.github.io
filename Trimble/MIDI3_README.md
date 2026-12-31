# Müller-Elektronik MIDI 3 — Firmware Reverse-Engineering Findings

Notes on the Müller-Elektronik MIDI 3.0 job computer, from static analysis of
the sprayer firmware `SPR_MIDI_3 V07.10.05.33`, with a few remarks on the
hoeing firmware `HOE_MIDI_3 V01.03.00.13`. Müller-Elektronik was acquired by
Trimble in 2017, which is why this sits next to the other Trimble notes.

The section-control notes also use one real device descriptor capture. Nothing
else was confirmed on a live machine. In the documents, **V** or "verified"
means read from the decompiled code, and **I** or "inferred" means a
conclusion that was not traced end to end. `FUN_…` names are Ghidra's, and the
number is the function address.

| Document | Topic |
|---|---|
| [MIDI3_MEC_CONTAINER_FINDINGS.md](MIDI3_MEC_CONTAINER_FINDINGS.md) | `.mec` firmware container format, `$IOP` fragments |
| [MIDI3_HARDWARE_FINDINGS.md](MIDI3_HARDWARE_FINDINGS.md) | MCU, memory map, external SDRAM and flash |
| [MIDI3_RATE_CONTROL_FINDINGS.md](MIDI3_RATE_CONTROL_FINDINGS.md) | l/ha rate regulator: motor and PWM valve, pressure mode, feed-forward |
| [MIDI3_SECTION_CONTROL_DDI_FINDINGS.md](MIDI3_SECTION_CONTROL_DDI_FINDINGS.md) | Section-control DDI modes (old/new, condensed/per-element, nozzle control), checked against AOG-TaskController |
| [MIDI3_SECTION_TIMING_FINDINGS.md](MIDI3_SECTION_TIMING_FINDINGS.md) | Main valve vs section valve timing through DDI 205/206 |
| [MIDI3_SECTION_CONTROL_LICENCE_FINDINGS.md](MIDI3_SECTION_CONTROL_LICENCE_FINDINGS.md) | SECTION-Control licence gate: that it exists, not how it decides |
| [MIDI3_BOOM_HEIGHT_FINDINGS.md](MIDI3_BOOM_HEIGHT_FINDINGS.md) | DISTANCE-Control: boom height and tilt regulation, sensor fusion, calibration |
| [MIDI3_OPEN_QUESTIONS.md](MIDI3_OPEN_QUESTIONS.md) | Open questions |
