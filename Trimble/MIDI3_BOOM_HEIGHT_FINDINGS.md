# MIDI 3 DISTANCE-Control (Boom Height and Tilt) — Firmware Reverse-Engineering Findings

How the Müller-Elektronik MIDI 3.0 sprayer job computer controls boom height
and tilt automatically (DISTANCE-Control, "DC" below). Müller-Elektronik was
acquired by Trimble in 2017, which is why this sits next to the other Trimble
notes. Everything here comes from static analysis of the sprayer firmware
`SPR_MIDI_3 V07.10.05.33.1`. Nothing was confirmed on a live machine.

Part of the [Müller-Elektronik MIDI 3 firmware notes](MIDI3_README.md).

**TL;DR.** Ultrasonic sensors measure the height on each side. Height is a
bang-bang regulator with a dead band (optionally pulsed) on the mean
clearance. Tilt uses a complementary filter: angle/slope sensors for the fast
part, the ultrasonic left−right difference for slow drift correction, then a
bang-bang regulator whose dead band widens when it starts hunting. With a
tractor gyro it also counters the boom roll before a curve builds up.

**V** = verified in decompiled code, **I** = inferred (units, names of outputs
and sensors). `cfg` = the non-volatile settings struct at `0xC0154ECC`. The DC
block is `cfg+0x500…0x54C` plus `0x8DE…0x8E4`. `FUN_…` names are Ghidra's, and
the number is the function address.

## 1. Architecture (V)

DC runs as its **own RTOS task** (`FUN_080307CC`, an endless loop waiting on event flags). It has two periodic
events:

| event | runs |
|---|---|
| bit 0 (height tick) | speed guard → mode manager `FUN_0808C974` → ultrasonic processing `FUN_0802EEF0` → **height regulators** `FUN_0812C3D0` (+ central `FUN_0811DBAC`) → outer-wing tilting `FUN_081313E0` |
| bit 8 (tilt tick) | **tilt estimator** `FUN_0811BC94` → calibration `FUN_080337C0` (mode 4) → **tilt actuator** `FUN_08135DCC` (modes 1/2) |
| bit 9 / bit 10 | force DC off (e.g. folding/transport) / abort + alarm `0x61` |

The tick periods were not identified. The filter cutoffs below are given relative to the sample rate.

**Control mode** `cfg+0x508` → `0x20017E80`: 0 off, **1 tilt only**, **2 height + tilt**, **3 height only**,
4 calibration. DC is only active when two machine-state conditions hold (booms unfolded etc., I). Any mode change
switches every DC output off.

**Guards (V):**
- Speed above `cfg+0x50B` km/h (valid 8…25) for more than 45 ticks → DC off and **alarm 81 "DC-The speed is
  too high"**.
- Speed = 0 → all lift/tilt outputs off, regulators inhibited until moving again.
- Sensor faults (voltage out of range, missing ultrasonic) debounced over more than 2 ticks → DC off and
  **alarm 49 "DC-Sensors are disturbed"**, plus the specific alarm (1…12, 55/56, 74, 101, 104).

## 2. Sensors and signal processing

### Ultrasonic heights (`FUN_0802EEF0`, V)

- Inputs: **left and right** US (+ **outer left/right** in "DC 4 sensor mode", `cfg+0x8DE` bit 0; + **middle**
  for central height control, `cfg+0x539` bit 0).
- **Outlier handling:** if a new reading jumps more than 59 units, a per-sensor "disturbance weight" w grows,
  and the reading is blended `(old·w + raw)/(1+w)`. Big jumps (crop, spray mist, ruts) are heavily damped;
  w decays when readings are consistent.
- Then a first-order low-pass with α = 0.2 and /10 (I: mm → cm): per-side height.
- **Clearance** = height − sensor offset (`cfg+0x538`; outer `0x53B`; middle `0x53A`). Mean clearance
  (left+right)/2 → `0x20017E4C`.
- **Tilt error, ultrasonic:** `0x20017DF8 = left − right`, plus a filtered rate of change.
- **Low-point guard** `0x20017F30`: how far either side is below a minimum (`cfg+0x515` selects a fixed 20…170
  or a value derived from width and work height). Held with a decaying timer and added to the height target.

### Angle / slope sensors (`FUN_0811BC94`, V)

- Analog inputs `0x21C`, `0x21D`, `0x21B` (valid ≈ 0.5…4.5 V; outside that → sensor fault).
  - I: angle sensor (boom vs frame), slope sensor, height-angle/second slope sensor. These match alarms 1, 2
    and 74.
- Each one goes through a **3rd-order IIR low-pass** chosen by `cfg+0x507`:

  | `0x507` | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
  |---|---|---|---|---|---|---|---|---|
  | −3 dB (× sample rate) | off | 0.0167 | 0.0205 | 0.0256 | 0.0320 | 0.0384 | 0.0447 | 0.0543 |

  Coefficients are in the firmware at `0x0802FF20`. Denominator `[1,a1,a2,a3]`, symmetric numerator
  `[b0,b1,b1,b0]`, unity DC gain.
- The value is converted to the **same unit as the ultrasonic difference** (cm of left−right):
  `(raw − zero) × factor`. Zeros `cfg+0x51C/0x51E/0x528` and factors `0x510/0x512` (×1/1000) come from
  calibration (§5).

### Fusion → tilt error `0x20017ED8` (V; interpretation I)

A **complementary filter**: the angle/slope sensors give the fast, noise-free part, and the **ultrasonic
left−right difference corrects drift slowly**:
- fast term: sensor angle in cm minus the US difference, scaled (`cfg+0x50E` gain)
- slow term: an integrator that adds `US diff / T` each tick, where T depends on the size of the difference.
  Small errors integrate faster; large ones (≥ 120…180 cm, i.e. implausible) only leak away.
  T = `270 − cfg+0x516` ("**DC deriv int filter**") × 1/2/4/8.
- output = US diff + fast term + slow term (− a rate term in some sensor modes)
- the sensor configuration (`0x20017E7F`, 1…4, or `0x80` = ultrasonic only) selects which analog sensors take
  part. Where it is set was not traced.

**Curve anticipation (V):** if a tractor gyro is present (`cfg+0x539` bit 1), lateral acceleration ≈ speed ×
yaw rate is low-passed (15/16). Its change over 4–9 samples × **`cfg+0x52C` "DC curve anticipation factor"**
is added to the tilt error, so the boom is countered *before* it rolls in a curve. There is a dead band of
`cfg+0x805`/100.

## 3. Height regulator (`FUN_0812C3D0`, V)

**Target** = height set point + low-point guard. **Measured** = mean clearance.

- **Set point** (`FUN_0808C974`):
  - spraying → **work height** `cfg+0x520`
  - not spraying (headland) → **no-work height** `cfg+0x524`, or work height + offset when `cfg+0x50A`
    bit 6 is set
  - 300 = lift to top; 0 = lower
- **Bang-bang with dead band** ± `cfg+0x50C`:
  - above target + band → output `0x21` (I: lower)
  - below target − band → output `0x22` (I: raise)
  - inside the band → all lift outputs off
- **Pulse mode** (`cfg+0x514` ≠ 0): each correction is a pulse of N ticks followed by a pause of `0x514` ticks.
  With 0 the valve stays open until the height is back in the band.
- **Central height control** (`FUN_0811DBAC`, `cfg+0x539` bits 0 + 3, `0x506` bit 4): the same logic on the
  middle sensor, with outputs `0xA1`/`0xA2`.

## 4. Tilt regulator (`FUN_08135DCC`, V)

- **Bang-bang on the fused tilt error with an adaptive dead band** `0x20017F28`:
  - |error| > band → tilt output `0x1F` or `0x20` (by sign)
  - the band starts at `cfg+0x50D` and is widened (up to 2×) when corrections keep alternating, i.e.
    hunting/oscillation
  - the band is reset to `0x50D` at standstill / when inhibited
- **Outer wing tilting** (4-sensor mode, `FUN_081313E0`): per side, compares outer and inner clearance against
  tolerance `cfg+0x8E0`. The correction is a **time-proportional pulse**: length = gain `cfg+0x8DF` × error /
  250 (minimum 20). Outputs `0x23`/`0x25` (right) and the left equivalents.

## 5. Calibration (`FUN_080337C0`, V)

| step | what is stored |
|---|---|
| **Horizontal** | with the boom level (\|US diff\| < 40, rate < 3): current filtered sensor raws → zeros `0x51C/0x51E/0x528` |
| **Manual** | tilt the boom by hand: Δ(US left−right) ÷ Δ(sensor raw) → factors `0x510`, `0x512` (×1000). If Δraw < 75 → "not correctly installed" alarms |
| **Auto** | the ECU tilts the boom itself (outputs 0x1F/0x20) and measures the response → `0x50E` (×1000) |

A checksum `cfg+0x518` = sum of the calibration words is checked at start-up (`FUN_0802FAEC`).

## 6. Parameters

| cfg | type | meaning (log string) |
|---|---|---|
| `0x507` | u8 | sensor filter cutoff index 0…7 |
| `0x508` | u8 | DC control mode 1…3 |
| `0x50A` | bits | options (bit 6 = no-work height is an offset; others: sensor/feature flags) |
| `0x50B` | u8 | max speed for DC (km/h, 8…25) |
| `0x50C` | u8 | height dead band (5…50) |
| `0x50D` | u8 | tilt dead band (10…50) |
| `0x50E/0x510/0x512` | s16/1000 | calibration gains; `0x510` = "chassis/boom transfer factor" |
| `0x514` | u8 | height pulse pause (0 = continuous) |
| `0x515` | bits | low-point guard mode |
| `0x516` | u8 | "deriv int filter" (30…240) → integrator time constant |
| `0x51C/0x51E/0x528` | u16 | sensor zeros |
| `0x520` / `0x524` | float | work height / no-work height (or offset) |
| `0x52C` | float | curve anticipation factor (0…999) |
| `0x534` | float | USHR tolerance (mm ×10) |
| `0x538/0x53A/0x53B` | u8 | sensor offsets (inner/middle/outer) |
| `0x539` | bits | 0 middle sensor, 1 tractor gyro (curve anticipation), 2/3 central height control |
| `0x8DE` | bits | 0 = 4-sensor (outer) mode, 1 = outer tilting active |
| `0x8DF` / `0x8E0` | u8 / float | outer tilting gain / tolerance |

## 7. Not done / open

- Tick periods (needed to turn the filter cutoffs and T into Hz/seconds).
- Where the sensor configuration `0x20017E7F` and the pulse length `0x20017F46` are set. That code is not
  decompiled yet.
- Output ID → physical valve mapping is inferred (`0x1F/0x20` tilt, `0x21/0x22` lift, `0x23/0x25` outer).
- Ultrasonic sensor transport (alarm 101 "US sensors connection error" suggests a bus) and the "HAHR"/"USHR"
  variants (height via a hydraulic height-angle sensor) were not analysed.
- A **diagnostic stream** exists: with flag `0x20017E86` the task sends frames tagged `0xF0`/`0xF1`/`0xF2` with
  raw sensors, US diff, curve term, fused error and heights (`FUN_080A5DE4`). Could be useful for logging a
  real machine.
