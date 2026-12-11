# CAT D3 implement-connector CAN probe

Interoperability work on your own machine: make the CAT recognise an attachment
on the implement connector, trigger **"Enable Attachment Mode?"**, then capture
and decode the joystick commands it routes out. J1939 / ISO 11783, 250 kbit/s,
29-bit IDs, PEAK PCAN-USB via `python-can` (pcan backend).

## Files
| File | What it is |
|------|------------|
| `cat_implement_probe.py` | Live probe: logs all rx, does Address Claim + 0xFDDB tx (steppable), flags new IDs / A1 byte2 changes, and decodes the 0xFDD6–0xFDDB joystick block. |
| `gen_pcan_list.py` | Generator for the PCAN-Explorer transmit list (IDs computed, never hand-typed). |
| `pcan_transmit_list.txt` | The ready transmit list (regenerate any time). |

## Safety (read before arming TX)
- Starts **listen-only** (hardware passive: the controller does not even ACK).
- TX is armed only with `a`; that reopens the channel ACTIVE.
- **ESC = hard abort**: stops all tx, drops back to listen-only.
- No flooding: only the 100 ms 0xFDDB + on-request Address Claim responses.
- **Implement / boom lowered and clear** the whole time.

## Run
```powershell
python cat_implement_probe.py           # edit CHANNEL/BITRATE at top if needed
python gen_pcan_list.py > pcan_transmit_list.txt
```
If the channel won't open: check the dongle, confirm the channel name
(`PCAN_USBBUS1` = first USB dongle), and close PCAN-View (it grabs the channel).

## Keys
```
a   ARM tx (passive -> active; start claim + 100 ms 0xFDDB)
ESC ABORT tx (active -> listen-only)
f   per-second frames/s readout on/off
TEST A (0xFDDB):  n / p  step byte2 +/-      x  one-shot byte2 sweep 0x00..0x0F
TEST B (NAME):    [ ]    function -/+        g  industry group 2<>3
                  v      vehicle system 0<>1 b  auto NAME sweep (func 128..255)
d   INTERROGATE A1: global bus enumerate + request its ID/capability PGNs
k   BROADCAST our Control Function Functionalities (PGN 0xFC8E) via BAM
s   GRAND CAMPAIGN on/off (sweep func x IG x VS x byte2 unattended)
i   announce mode on/off (speculative identity broadcasts)
j   joystick decoder on/off (0xFDD6..0xFDDB)
c   capture current joystick frames as rest/center baseline
r   reset the "new ID" table
h   help    q   quit
```
Any NAME change (`[ ] g v`) re-sends the Address Claim immediately when armed.
The live display flags non-heartbeat frames by class (`PropA`, `PropB`, `DM1`,
`AddrClaim`, `Request`) with a `<== WATCH` marker on the ones that matter.

## Procedure
**TEST A — 0xFDDB handshake (start here).** Watch the quiet bus a few seconds
(baseline), press `a` to claim SA 0x80 and start the 100 ms 0xFDDB, then `n`/`n`
or `x` to walk byte2 0x00→0x0F, a few seconds each. Watch the display + the CAT
screen for: the "Enable Attachment Mode?" prompt, a change in `0x18FDDBA1` byte2,
any new ID, or a request to 0x80 (`0x18EA80A1`).

**TEST B — NAME variation (primary lever: no detect pin, no menu).** The machine
recognises a smart attachment purely from CAN, most likely by the Address Claim
NAME. Arm, then walk the NAME live: `[`/`]` step the function (128..255), `g`
toggles industry group, `v` toggles vehicle system — each re-claims instantly.
Or press `b` for an automatic function sweep. Watch for the CAT prompt, a request
arriving at 0x80, or any new `PropA`/`PropB` ID appearing.

**TEST C — joystick decode.** Once attachment mode is on (or manual aux hydraulic
works): press `j`, with joysticks centred press `c` to capture the rest baseline,
then move **one axis at a time**. The decoder prints which byte(s) changed and
their delta vs rest (`b3:02->05 (d+3 ^07)`) — that empirical map is the reliable
truth. A `[ref? ...]` overlay shows the standard SAE Basic Joystick Message
interpretation (10-bit X position + 2-bit direction flags) **to sanity-check, not
to trust** — CAT uses priority 6 instead of the textbook 3, so verify every field
empirically against the Danfoss JS6000 manual / J1939 Digital Annex.

**GRAND CAMPAIGN — sweep everything (`s`).** Fast first pass over the whole space:
every function 128..255 x industry group {2,3} x vehicle system {0,1} (and byte2,
if you widen `CAMPAIGN_BYTE2`). Arm first, then press `s`. It re-claims a new NAME
every `CAMPAIGN_DWELL_S` (default 1.2 s) and logs the exact combo on each step
(~512 combos ~= 10 min). It **auto-pauses and prints the winning combo** the moment
the machine does anything new (request to 0x80, new PropA/PropB/other ID, A1 byte2
change, or joystick axes leaving FF), so an unattended run won't blow past it. You
can also just watch and hit ESC/`q` yourself. Then narrow the ranges in the CONFIG
block and run a slower confirm pass. Everything is in the CSV regardless, so you
can correlate any reaction to the combo active at that timestamp.

## Logs
Every run writes `cat_probe_YYYYMMDD_HHMMSS.csv`: ISO time, relative seconds,
dir (RX/TX), ID, ext flag, dlc, data hex, the tx byte2 active at that instant,
and a note (`NEW-ID`, `A1-BYTE2-CHANGE`, `REQ->us`, `JOY-CHANGE`, `baseline`).
```

## NAME bit layout (ISO 11783, little-endian in the data bytes)
```
byte0..3  Identity (low 21 bits) + Manufacturer (high 11 bits)
byte4     ECU Instance (bit0..2), Function Instance (bit3..7)
byte5     Function (8 bits)
byte6     bit0 reserved(0), bit1..7 Vehicle System   (VS = byte6 >> 1)
byte7     bit0..3 VS Instance, bit4..6 Industry Group, bit7 Arbitrary-Addr-Capable
```
A1's NAME (`7A AA 10 01 00 81 02 20`) decodes to mfg=8, func=129, VS=1, IG=2 — our
claim copies that class and differs only in the identity number.
