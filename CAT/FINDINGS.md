# CAT D3 implement-connector CAN — findings, theory & open questions

Reverse-engineering notes from trying to make a **Caterpillar D3-series** skid
steer / compact track loader recognise a **custom implement** on its attachment
connector, so it offers *"Enable Attachment Mode?"* and routes the joystick
commands out to the connector (to drive a home-built implement from the machine's
own joysticks). Own-machine interoperability work, J1939 / ISO 11783.

> **Status: gate not yet triggered.** We have fully characterised the ECU on the
> attachment port and ruled out the tractable J1939 hypotheses. The recognition
> is almost certainly either proprietary and/or lives on a different bus. This
> doc records what we know so the search can be resumed efficiently.

---

## 1. What a real Cat Smart Attachment does

Cat's **D3 Series** machines support **Smart Attachments** — plug-and-play tools
the machine recognises automatically, then unlocks *Machine Control* vs
*Attachment Control* modes and remaps the joysticks to the tool (blade tilt/lift/
angle, backhoe boom/stick/bucket/swing, etc.).

- Guide to Smart Attachments: <https://www.cat.com/en_US/articles/ci-articles/guide-to-smart-attachments-construction.html>
- D3 Smart Attachments overview: <https://www.cat.com/en_AU/campaigns/npi/d3-series/smart.html>
- Press release (dozer blade, grader blade, backhoe): <https://www.cat.com/en_US/news/machine-press-releases/Cat-SMART-Attachments-New.html>
- Smart Dozer Blade: <https://www.cat.com/en_US/campaigns/awareness/attachments-at-work/cat-attachments-volume-1/smart-dozer-blade.html>
- Smart GB120 grader blade: <https://www.cat.com/en_US/products/new/attachments/blades/grader-blades/104980.html>
- Construction Equipment coverage: <https://www.constructionequipment.com/earthmoving/skid-steer-loaders/news/10756675/video-caterpillar-releases-smart-tech-for-attachments>
- **External control kit for older D/D2 machines** (adds a *third joystick* for
  blade raise/lower, tilt, angle, wing): <https://www.equipmentworld.com/15382600>

**Why this matters for the RE:** the genuine Smart Attachments carry their own
ECM that performs the recognition handshake. The external-control-kit detail is a
strong hint that blade/attachment functions are driven over a dedicated control
path (a kit with its own joystick), not simply unlocked on the base machine's
sticks — consistent with what we see on the bus (below).

Relevant protocol references:
- SAE J1939 Basic/Extended Joystick Message block = PGN 0xFDD6–0xFDDB (64982–64987).
- Danfoss JS6000 J1939 joystick spec (free, has the BJM byte/bit layout):
  <https://manualshive.com/en/manual/danfoss/js6000/3473871?page=23>
- ISOBUS.net SPN/PGN database: <https://beta.isobus.net/isobus/>

---

## 2. Setup

- PEAK **PCAN-USB** wired to the **attachment connector** (where the tool plugs in).
- `python-can`, pcan backend, **250 kbit/s**, 29-bit extended IDs.
- Tooling in this folder (`cat_implement_probe.py`, `gen_pcan_list.py`,
  `analyze_log.py`) — see [README.md](README.md). All logs are timestamped CSVs.
- **No detect/presence pin** on the connector, and the display's attachment menu
  has **no entry for smart attachments** → recognition is purely over CAN.
- **No real Cat Smart Attachment available** to capture as ground truth.

---

## 3. What we measured — the ECU "A1"

One ECU is present on the attachment port, source address **0xA1**:

| Observation | Detail |
|---|---|
| Heartbeat | `0x18FDDBA1`, every 100 ms, data `FF FF 02 FF FF FF FF FF` |
| PGN meaning | 0xFDDB is in the J1939 **joystick-message** block → this is a joystick message; the `FF` axis bytes = *"not available"* (joystick **not routed** out while no attachment is recognised); byte index 2 = `0x02` (likely detent/status) |
| NAME (`0x18EEFFA1`) | `7A AA 10 01 00 81 02 20` → mfg **8 (Caterpillar)**, function **129**, vehicle system **1**, industry group **2**, arbitrary-address 0 |
| Bus enumerate | global Address-Claim request → **only A1 answers**. No hidden/second ECU on this port |
| Identity requests | A1 **NACKs all**: Software ID 0xFEDA, Component ID 0xFEEB, ECU ID 0xFDC5, **Control Function Functionalities 0xFC8E**, DM1 0xFECA, DM2 0xFECB, 0xFEDB, 0xFD8C (NACK broadcast as `0x18E8FFA1`, control byte 0x01) |
| Address management | A1 sends `0x18EA80A1` = *Request for Address Claim* to our node 0x80 → it tracks our claimed node and does normal J1939 address management with us |
| No-ACK behaviour | with nothing to ACK its frames, A1 retransmits the heartbeat at ~770 frames/s (a CAN no-ACK retransmission storm, not an application event) |

---

## 4. Tests run and results

| Test | What was sent | Result |
|---|---|---|
| **A — 0xFDDB handshake** | Claim SA 0x80, broadcast our own `0x18FDDB80`, sweep byte index 2 `0x00..0x0F` | No change. A1 heartbeat payload never moved; no prompt |
| **B — NAME variation** | Address Claim with function 128..~185 × industry group {2,3} × vehicle system {0,1} (234 of 512 combos) | No reaction |
| **Interrogate** | Global enumerate + request A1's ID/capability PGNs | Only A1 present; A1 **NACKs everything**; A1 requested our Address Claim |
| **Identity announce** | Broadcast Software ID / Component ID from 0x80 | No reaction |
| **CFF announce** | Broadcast our own **Control Function Functionalities (0xFC8E)** via J1939 BAM (multi-packet) | No reaction |

Across every run the A1 heartbeat stayed `FF FF 02 FF FF FF FF FF` and no new
arbitration ID ever appeared.

---

## 5. Theory

1. **A1 on the attachment stub is a joystick-message broadcaster + address
   manager — not the ECU that decides attachment mode.** It streams the joystick
   PGN to the port continuously (axes blanked until a tool is recognised) and
   politely answers address/identity requests, but it never changes state in
   response to anything we send.
2. **The "Enable Attachment Mode?" decision and the joystick-remap logic live
   elsewhere** — most likely the cab display / main machine controller on the
   machine's **main CAN bus**. If A1 does not gateway our attachment-claim onto
   that bus, the deciding ECU never hears us, so nothing we do on the stub can
   trip the prompt.
3. **Recognition is not standard J1939 identity.** A1 NACKs every standard ID and
   capability PGN, including 0xFC8E. On CAT this is very likely a **proprietary
   exchange** (Proprietary A `0x18EFxxyy` directed frames and/or Proprietary B
   `0x18FFxxxx` broadcasts) that only a genuine Smart Attachment ECM performs —
   possibly a specific attachment-ID message or a challenge/response.
4. The external-control-kit evidence (a separate kit with its **own** joystick for
   blade functions) reinforces that attachment control is a dedicated subsystem,
   not merely a software unlock on the base sticks.

---

## 6. What's missing (the blockers)

- **Ground truth:** a capture of a *real* Cat Smart Attachment (dozer/grader blade
  or BH130 backhoe) during plug-in. One short sniff would reveal the exact
  recognition frames and collapse the entire search space.
- **The right bus:** access to the machine's **main CAN bus** (cab/diagnostic),
  where the display and attachment-mode logic probably live — plus knowing whether
  A1 bridges the stub to it.
- **The proprietary spec:** CAT's attachment-recognition PGN/handshake content
  (0xEF/0xFF), which is not publicly documented.

---

## 7. Next steps

1. **Two-bus capture.** Tap the stub *and* the main machine bus simultaneously;
   sniff while operating the attachment menus. Find where the prompt logic sits
   and whether frames injected at the stub appear on the main bus (is A1 a
   gateway?).
2. **Get a reference capture** from a genuine Smart Attachment (own, borrowed, or
   a dealer/service recording).
3. **Finish the NAME sweep** to function 255 for completeness (low probability).
4. If the main bus is reachable: watch for the specific PGN that gates the prompt,
   then replay/synthesise it.

---

*Own-machine interoperability research. Not affiliated with or endorsed by
Caterpillar. "Cat", "Caterpillar" and product names are trademarks of their
owner; links above are to the manufacturer's public pages for reference only.*
