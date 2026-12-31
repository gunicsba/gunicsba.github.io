# MIDI 3 — Main valve vs section valve timing (DDI 205/206)

Part of the [Müller-Elektronik MIDI 3 firmware notes](MIDI3_README.md).

Firmware `SPR_MIDI_3 V07.10.05.33.1`. Status: **verified** in code. Practical relevance today is low,
because AOG has no way to use per-implement look-ahead times. Nice to know.

## Settings (ms, per boom)

| setting | cfg offset (boom 1 / boom 2) |
|---|---|
| Main On/Off "On" delay | `0x1C8` / `0x1CE` |
| Sections On delay | `0x1CA` / `0x1D0` |
| Sections Off delay | `0x1CC` / `0x1D2` |
| single-delay mode (no separate main delay): "TC Delay Section-Main On/Off On" / "TC Delay Section Off" | `0x1C0` / `0x1C2` |

`cfg+0x1BD` bit0 = separate main delay in use, bit1 = two booms.

## Behaviour

The ECU does **not** time the main valve against the section valves itself. It changes the look-ahead it
advertises to the TC through **DDI 205 (SC Setpoint Turn-On Time)**:

1. **Main valve closes** (whole boom off): DDI 205 = **Main On** delay. The next switch-on has to fill and
   pressurize the line through the main valve (`FUN_080CE04C`).
2. **Main valve opens:** DDI 205 stays at Main On for `(MainOn − SectionOn)` ms, counted down in 50 ms ticks
   (`FUN_080BFDB0`). Then it switches to **Sections On** and pushes the change to the TC (`FUN_08071450`).
3. **DDI 206 (Turn-Off Time)** is always the **Sections Off** delay. There is no separate main-off time.
4. In single-delay mode, DDI 205/206 are constant.

The DPDs 153/154 have triggers *time + on-change*, so a TC can subscribe to changes.

## Not verified

- The output stage: whether the main and section valve outputs are driven at the same instant.
- The tick period. 50 ms is implied by the `/50` conversion.

## While the main valve is closed

The rate regulator switches to **headland pressure regulation** (see [rate control](MIDI3_RATE_CONTROL_FINDINGS.md)): it holds a target pressure, so
switching on is quick.
