# MIDI 3 — Open questions and next steps

Part of the [Müller-Elektronik MIDI 3 firmware notes](MIDI3_README.md).

| topic | status | next step |
|---|---|---|
| **DISTANCE-Control** (boom height/tilt) | done → [boom height](MIDI3_BOOM_HEIGHT_FINDINGS.md) | open: tick periods, sensor-config variable `0x20017E7F` and pulse length `0x20017F46` writers, HAHR/USHR variants, diagnostic stream frames |
| Section control with **EDS** (nozzles) | firmware rules known, no capture | get a DDOP from a machine with EDS; check the Unit-DET + condensed nozzle-count mismatch |
| Old-SC translation on the wire | code only | capture a DDOP with ISO option bit 0x08 clear |
| Valve output stage (main vs section valve timing) | not traced | follow `0x2001783A` / `0x20017814` (motor valve task `FUN_080732F0`) and the section output writer |
| Time units of motor-valve pulses | inferred µs | confirm in the motor task |
| `CheckCRC` CRC32 variant | unknown | only needed for building `.mec` files |
| Licence check details | deliberately not analysed | — |
| ECU2 apps (`WS_IO_1`, `WS_F2`) | not analysed | same Ghidra flow |
| Hoeing app | not analysed (sprayer fork) | diff against the sprayer for hoe-specific code |
