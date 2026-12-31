# MIDI 3 — Section control DDIs: "old" vs "new" SC DDIs, condensed vs per-element

Part of the [Müller-Elektronik MIDI 3 firmware notes](MIDI3_README.md).

Firmware: `SPR_MIDI_3 V07.10.05.33.1` (ECU1 app). Function addresses refer to that build.
**Verified** = read from decompiled code or seen in a real capture. **Inferred** = consistent with the code
but not traced end to end.

## TL;DR for the Task Controller

- The MIDI 3 can present section control in **4 ways**, chosen by two configuration bits on the implement.
  The TC cannot negotiate them.
- The firmware **always sends every template object**. It only filters DET child lists, so the pool
  contains many **orphan DPDs** (e.g. settable DDI 289 and 291…305 that belong to no element). A TC must
  look only at **DPDs that are linked from a DET**.
- AOG-TaskController (`test/integration-build`, 2026-10-13) handles the captured configuration correctly
  and fails on the other three. See [§6](#6-validation-against-aog-taskcontroller).

## 1. Configuration bits (verified)

Persistent "ISO options" byte `cfg+0x3D`, unpacked at start-up:

| bit | flag (RAM) | set | clear |
|---|---|---|---|
| 0x04 | `0x200170BD` **inverted** | condensed work state (CWS) **off** | CWS **on** |
| 0x08 | `0x200170BE` | **new** SC DDIs | **old** SC DDIs |
| 0x40 | `0x200170C1` | EDS nozzles are **Unit** DETs | EDS nozzles are **Section** DETs |
| 0x02 | `0x200170C2` | "AEF compliant PCS" | |
| 0x01 | – | prescription deviation timeout | |
| 0x10 / 0x20 | `0x200170BF` / `0x200170C0` | pointer parsing / 2nd connector | |

The bench capture (`ME_SPRITZE_SPR_MIDI_3_11sec.ddop`) has **new SC + CWS on**. Factory defaults are unknown.
Each flag is folded into the DDOP **structure label** (`FUN_080ED7BC`), so changing a bit makes a new pool.

## 2. Template objects

| DPD obj | template DDI | name |
|---|---|---|
| 111 | 289 (0x121) | Setpoint Work State, settable |
| 112 | 160 (0xA0) | Section Control State, settable |
| 117…132 | 161…176 | Actual Condensed Work State 1-16 … 241-256 |
| 133 | 141 (0x8D) | Actual Work State |
| 134…149 | 290…305 | Setpoint Condensed Work State 1-16 … 241-256, settable |
| 153 / 154 | 205 / 206 | SC Setpoint Turn-On / Turn-Off Time (see [section timing](MIDI3_SECTION_TIMING_FINDINGS.md)) |

Elements: device = 0, connector = 1, **boom = function element 2 (DET 3)**, sections = 10…, EDS nozzles = 1000….

## 3. What the firmware does (verified)

**DDI translation, old SC only** (`FUN_080EAB0C`, applied to *every* DPD object when the pool is emitted):
DDI 289 → 141, DDI 290…305 → 161…176, `properties |= default`, `triggers |= time + on-change`.
In old mode one DDI carries both setpoint and actual.

**Child-list filter** (`FUN_080EA6F4`). `N = ceil(sections / 16)`, capped at **8**. With EDS, N counts nozzles.

| element | new + CWS | old + CWS | new, per-element | old, per-element |
|---|---|---|---|---|
| boom (elem 2) | 161…160+N, 290…289+N | 161…160+N (translated from 290…) | no condensed | no condensed |
| each section | no 289/141 | no 289/141 | **289** (settable) + **141** | **141** (settable, translated from 289) |

**Orphans:** everything else stays in the pool, unlinked. In the real capture, objects 111 (289),
118…132 (162…176) and 135…149 (291…305) are orphans.

**EDS** (individual nozzle switching):
- Nozzles are elements 1000…. With `0x40` clear, the section DETs (11…28) are **retyped to Function** and the
  nozzles stay Section DETs, so the nozzles *are* the sections.
- With `0x40` set, the nozzles are Unit DETs. The condensed groups still count **nozzles** (inferred: possible
  mismatch with a TC that counts Section DETs).
- Not validated, because no EDS capture exists.

**Runtime bindings** (`FUN_080C06D0`): setpoint entries carry a second DDI, which looks like an accepted alias
(inferred): `290+i ↔ 161+i`, `289 ↔ 141`, `160 ↔ 0xE000` (proprietary). Actual feedback is packed 2 bits per
section, 16 per word (`FUN_08067264`).

## 4. Optional per-section rate

With spot spraying or section rate control enabled, every section also links DDI 1/2 (volume per area),
0x8C (setpoint %) and 0x134 (actual %). These are present in the capture and unaffected by the SC bits.

## 5. Recommended TC behaviour

1. Build the set of **linked** DPDs (object id appears in some DET's child list). Ignore everything else.
2. On the boom element: settable **290+** → modern; else settable **161+** → legacy (write and read 161+).
3. Otherwise on section elements: settable **289** → per-element modern (actual on 141 of the same element);
   settable **141** → per-element legacy.
4. "Is it settable?" must check the **linked object for that (DDI, element)**, not the first object in the pool
   with that DDI.
5. With EDS, map sections by DET type and parent, not by expected counts. At most 8 condensed groups.

## 6. Validation against AOG-TaskController

Method: a script derives the four variants from the real capture using the firmware rules in §3. The **new + CWS variant reproduces the capture byte for byte**, which validates the filter rules.
Each variant is then run through a Python **mirror** of the TC logic (`activate_object_pool` detection,
`request_measurement_commands` element mapping, `send_section_setpoint_states`, `is_ddi_settable`) from
`test/integration-build` @ `8ed7b35`.

| variant | TC picks | TC sends | why |
|---|---|---|---|
| `MIDI3_newSC_CWS.ddop` (= real capture) | DDI290 | ✅ 290 → elem 2 | |
| `MIDI3_newSC_perElement.ddop` | DDI290 | ❌ nothing | detection sees **orphan** 290 objects; per-element **289** is not a supported method |
| `MIDI3_oldSC_CWS.ddop` | DDI161 | ❌ nothing | `is_ddi_settable(161)` returns the first pool object with DDI 161, which is the **orphan non-settable** 117 |
| `MIDI3_oldSC_perElement.ddop` | DDI161 | ❌ nothing | orphan translated 161 objects trigger legacy detection; there is no linked 161, and per-element is never enabled |

Caveats:
- Only the first variant is a real capture. The old-SC translation is from code and has not been seen on the
  wire.
- The TC logic was mirrored in Python, not executed. The results describe the October 2026 state of
  the TC and may have changed since.
- Minor: in the captured mode DDI 289 is orphaned, so the TC logs "DDI 289 (SetpointWorkState) not available!"
  on every setpoint send.

## Firmware references

| function | role |
|---|---|
| `0x080EAB0C` | old-SC DDI translator |
| `0x080EA6F4` | DET child-list filter + DET retyping (EDS) |
| `0x0806C9F4` | DDOP emitter (walks template, calls the two above) |
| `0x080ED7BC` | structure label (includes option bits) |
| `0x080C06D0` | runtime DDI ↔ variable binding table |
| `0x08067264` | actual work state builder (per-element bytes / packed condensed) |
