# MIDI 3 — Rate control (l/ha) and the regulating valve

Part of the [Müller-Elektronik MIDI 3 firmware notes](MIDI3_README.md).

Firmware `SPR_MIDI_3 V07.10.05.33.1`. Confidence per item: **V** = verified in decompiled code,
**I** = inferred (meaning of a variable or unit).

The firmware is soft-float. All maths runs through `__aeabi_*` helpers, which were identified by emulation. `cfg` = the NV parameter struct at SDRAM `0xC0154ECC`.

## 1. Inputs

| quantity | how it is computed | where |
|---|---|---|
| **Target rate** (l/ha) | `cfg+0x140` × rate % (`0x20017842`, 100 = 100 %, +/- keys step by `cfg+0x182`) × correction `0x20017850`. With TC/ISOBUS: DDI 1 value / 100 (mm³/m² → l/ha) | `FUN_080AE1DC` (V) |
| **Area rate** (m²/s) | speed (m/s) × active width (m). Simulated speed: km/h × m / 3.6 | `FUN_0811E594` (V) |
| **Flow** (l/s), flow meter | input channel `0x20C` frequency ÷ pulses/l (tank- or nozzle-method calibration). Minus the return-flow meter (`0x20D`) if fitted | `FUN_0811E594` (V) |
| **Flow**, pressure based | nozzles × nozzle flow (`cfg+0x1E8`) × √pressure (nozzle law), plus a correction above 3 bar | `FUN_0811E594` (V) |
| **Actual rate** (l/ha) | flow (l/s) × 10000 ÷ area rate | `FUN_0811E594` (V) |

**Flow vs pressure source** (`FUN_080B81B4`, `FUN_080B8298`, V): expected flow (l/min) = target ÷ 10000 ×
speed × width × 60. If it is above `cfg+0x17C` the flow meter is used, otherwise pressure. The source only
switches after **4 consecutive agreeing decisions**. This is the "Combined Press/Flow Regulation" option:
flow meters are inaccurate at low flow.

## 2. The regulator — `FUN_081213B8`

Called periodically from `0x080C87E4`, right after the actual-rate calculation at `0x080C86CE`. It is also
called once immediately as a **feed-forward** (`FUN_0813F4B8`) when the active width changes: the predicted
actual is scaled by new width ÷ old width, so the valve jumps before the flow meter reacts. During that
transition the dead band is widened temporarily (`0x2001770C`, for 15 or 30 cycles).

Two actuator types, selected by config (`cfg+0x172 & 0x3F` and `0x200176D8`):

### 2a. Proportional motor valve (pulse-time control), V

- Direction: **close** if actual > target, else **open**.
- Pulse length = |target − actual| × gain × area rate × **Spraying Reg factor** (`cfg+0x156`) × 6.25.
  Capped at 500000 (I: µs, i.e. 0.5 s).
- If the computed pulse is shorter than the "small deviation timing" (`cfg+0x14E`), a dead band on
  r = target/actual applies (tol = 0 normally, widened after section switching):
  - 0.98 − tol ≤ r ≤ 1.02 + tol → **no pulse**
  - outside that band → short pulse (`cfg+0x14E` / 3)
  - outside 0.95 − tol … 1.05 + tol → "small deviation" pulse (`cfg+0x14E`)
  - r ≥ 2 → fixed large pulse (`cfg+0x150`)
- Gain is 1.0 normally, and different (e.g. 0.6) in some special modes.

**Slice-level mode** (stepper-like, `0x20017C10 == 1`): the error % maps to a step count through a
**3-segment piecewise-linear curve** (`FUN_08074810`). Its breakpoints are scaled with the current flow. Steps
are capped at a configured maximum, and direction + steps are handed to the motor task.

### 2b. PWM valve (duty 0…10000 = 0…100.00 %), V

Let e = target/actual − 1 (positive = under-applying).

- |e| ≤ 1 %: no change.
- **Normal (multiplicative):** shape the error:
  - |e| > 6 %: big = e ∓ 0.06, small = ±0.05
  - otherwise: big = 0, small = e ∓ 0.01

  Then `k = 1 + ((big + small × SmallDevFactor/10) / 4) × (RegFactorPWM/10) × gain`, with
  SmallDevFactor = `cfg+0x173` and RegFactorPWM = `cfg+0x174`. Finally `duty = duty × min(k, 3)`, capped at
  100 %.
- **Additive** when duty < 5 % or target ≤ 5 l/ha:
  `duty ± |target − actual| × 0.01 × gain × area rate × RegFactorPWM`.
- **Adaptive gain** (enabled by `cfg+0x19C`): the last 8 relative errors are kept.
  - If the newest 4 and the oldest 4 agree in sign (ratio > 0.8), the gain gets a boost
    `+= |sum| × 0x20017754`, up to 3.0.
  - Otherwise the boost decays (× 0.6) or resets.

  This acts as a gain-scheduled integral term.

### 2c. Pressure regulation, V (meaning of the individual targets: I)

Used in these cases:
- the main valve is closed: **headland pressure regulation**, target `cfg+0x190` (or `0x198`)
- pressure-based mode
- the F/P interaction pressure limit is active

Error = |p_target − p_actual| × gain × 64 × `cfg+0x183` → **additive** duty step (PWM) or pulse (motor).

### 2d. Flow/pressure interaction ("F/P interaction"), V/I

The nozzle law (flow ∝ √p, using `sqrt`/`pow`) predicts the pressure the rate will need. If that pressure
would leave [min, max] (`0x20017B5C`/`0x20017B60`), the regulator switches to pressure regulation at the
limit (`0x20017B88 = 1`). A nozzle coefficient (`0x20017B64`) is adapted.

## 3. Key parameters (VT/settings handler `FUN_080EF96C`)

| cfg | type | name in log string |
|---|---|---|
| `0x140` | float | Setpoint rate l/ha |
| `0x156` | float | Spraying Reg factor (motor valve). Displayed ×10 |
| `0x174` | float | Spraying Reg factor (for pwm). Displayed ×10 |
| `0x173` | u8 | Spraying Reg factor, small deviation (for pwm) |
| `0x14E` | u16 | Spraying Reg factor, small deviation timing (stored ×1000) |
| `0x810` | u8 | slice level for prop motor valve |
| `0x194` | u8 | Time to reopen the Reg Valve |
| `0x444` / `0x448` | float | Pulses/l main flow / filling |
| `0x17C` | float | flow threshold for flow ↔ pressure source |
| `0x182` | u8 | Setpoint % step |
| `0x420` | u8 | Prop pump level when spraying off (PWM %) |

## 4. Ideas for an AOG rate controller

The MIDI 3 design is a good template:
- regulate on **l/ha via area rate**, so gain scales with speed × width
- multiplicative PWM update with a ±1 % dead band, a separate small-error gain, and a ×3 step cap
- **feed-forward on width change**
- flow-meter → pressure fallback at low flow, with 4-cycle hysteresis
- headland pressure hold while the main valve is closed
