#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CAT D3 implement-connector CAN probe  (J1939 / ISO 11783)
==========================================================

Purpose
-------
Interoperability work on your OWN machine: get the CAT to recognise an
attachment on the implement connector so it offers "Enable Attachment Mode?".
This tool lets you drive TEST A (0xFDDB handshake) and TEST B (NAME variation)
from the plan, while logging every rx frame with a timestamp and the tx value
that was active at that moment.

Safety model (read this)
------------------------
  * Starts in LISTEN-ONLY (hardware passive) mode. The CAN controller does NOT
    even ACK while passive, so nothing you do can perturb the bus until you arm.
  * TX is armed explicitly with the 'a' key. Arming reopens the channel ACTIVE
    and begins the periodic Address Claim defence + 0xFDDB transmit.
  * ESC is a hard ABORT: it stops ALL tx immediately and drops the channel back
    to listen-only.
  * No flooding: only the periodic 100 ms 0xFDDB and on-request Address Claim
    responses are sent. Address Claim is re-sent only when the machine requests
    it (correct J1939 behaviour), plus once at arm time.
  * Keep the implement / boom LOWERED and clear while testing.

Keys (press in the console window)
----------------------------------
  a   ARM tx      (passive -> active; start claim + 100 ms 0xFDDB)
  ESC ABORT tx    (stop all tx; active -> passive/listen-only)
  n   byte2 +1    (step the 0xFDDB index-2 byte, wraps 0x0F -> 0x00)
  p   byte2 -1
  x   toggle auto-sweep of byte2 (dwell = SWEEP_DWELL_S per value)
  r   reset "new ID" table (re-learn the baseline bus)
  h   help
  q   quit (also aborts tx)

Requires: python-can with the PCAN backend, PEAK PCAN-USB adapter.
"""

import can
import csv
import datetime as dt
import msvcrt
import os
import sys
import time

# ----------------------------------------------------------------------------
# CONFIG  -- edit these if your setup differs
# ----------------------------------------------------------------------------
CHANNEL      = "PCAN_USBBUS1"   # PCAN channel name (PCAN_USBBUS1 = first USB dongle)
BITRATE      = 250_000          # 250 kbit/s
OUR_SA       = 0x80             # source address we claim for the "implement"

# --- our NAME (ISO 11783, 64-bit).  TEST A default = identical class to A1 ---
NAME_IDENTITY   = 0x1ABCDE      # arbitrary 21-bit identity number
NAME_MFG        = 8            # manufacturer code  (8 = Caterpillar)
NAME_ECU_INST   = 0
NAME_FUNC_INST  = 0
NAME_FUNCTION   = 129          # 0x81  (same as A1)
NAME_VEH_SYS    = 1            # vehicle system (same as A1)
NAME_VEH_SYS_I  = 0
NAME_IND_GROUP  = 2            # industry group 2 (agricultural/forestry); A1 uses 2
NAME_ARB_ADDR   = 0           # arbitrary-address-capable (A1 = 0)

# --- TEST B NAME sweep (now the primary lever: no detect pin, no menu) ---
NAME_FUNC_MIN   = 128         # J1939 function range to sweep
NAME_FUNC_MAX   = 255
NAME_SWEEP_DWELL_S = 4.0      # seconds per NAME before re-claiming the next

# --- announce mode (speculative): broadcast implement identity PGNs on arm ---
ANNOUNCE         = False      # toggle live with 'i'
ANNOUNCE_PERIOD_S= 1.0

# --- Control Function Functionalities (PGN 0xFC8E) announce, sent via BAM ('k') ---
# A1 NACKs 0xFC8E when asked, which suggests a smart attachment is expected to
# BROADCAST its own functionalities instead. The BAM transport framing below is
# correct J1939; CFF_PAYLOAD is a SPECULATIVE guess (ISO 11783-7 layout) - tune it.
# Per-functionality layout guess: [functionality_id, generation, n_option_bytes, *opts]
CFF_PGN      = 0xFC8E
CFF_PAYLOAD  = bytes([
    0x03,                     # number of functionalities (GUESS)
    0x00, 0x01, 0x00,         # functionality 0 (Minimum CF), generation 1, 0 options
    0x04, 0x01, 0x01, 0x00,   # functionality 4 (impl/TECU-ish), gen 1, 1 option = 0x00
    0x09, 0x01, 0x01, 0x00,   # functionality 9 (aux-valve-ish), gen 1, 1 option = 0x00
])  # 12 bytes -> forces the BAM (multi-packet) path
BAM_PRIORITY = 7              # J1939 transport protocol default priority
BAM_GAP_S    = 0.05           # 50 ms between BAM packets (spec: 50..200 ms)

# --- GRAND CAMPAIGN: sweep the whole space unattended, auto-pause on reaction ---
CAMPAIGN_FUNCS    = range(128, 256)   # J1939 function values to try
CAMPAIGN_IGS      = (2, 3)            # industry groups
CAMPAIGN_VSS      = (0, 1)            # vehicle systems
CAMPAIGN_BYTE2    = (0x02,)           # 0xFDDB byte2 per NAME; use tuple(range(16)) for full
CAMPAIGN_DWELL_S  = 1.2               # fast first pass; raise for a slower confirm pass
CAMPAIGN_AUTOPAUSE= True              # safety net: stop the moment the machine does anything new
CAMPAIGN_START    = 234                 # resume index: set to e.g. 234 to skip combos already done

# --- 0xFDDB transmit payload.  byte2 is the swept byte (TEST A). ---
FDDB_TEMPLATE   = [0xFF, 0xFF, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF]
FDDB_PERIOD_S   = 0.100        # 100 ms, matching the machine's A1
FDDB_BYTE2_MIN  = 0x00
FDDB_BYTE2_MAX  = 0x0F
SWEEP_DWELL_S   = 3.0          # seconds per value in auto-sweep
SWEEP_ONESHOT   = True         # True: stop at 0x0F (one pass); False: loop 0x00..0x0F

# --- the machine ECU we are talking to ---
MACHINE_SA      = 0xA1

# --- joystick block (TEST C).  PGN 0xFDD6..0xFDDB = 64982..64987 ---
# These are PDU2 (PF=0xFD) broadcast PGNs; PS byte = 0xD6..0xDB.
JOY_PS_LOW      = 0xD6
JOY_PS_HIGH     = 0xDB

LOG_DIR         = os.path.dirname(os.path.abspath(__file__))

# PGNs we can request from the machine (for reference / manual use)
PGN_SOFTWARE_ID = 0xFEDA
PGN_COMPONENT_ID= 0xFEEB
PGN_ECU_ID      = 0xFDC5
PGN_CFF         = 0xFC8E       # Control Function Functionalities

# PGNs to ask A1 about when interrogating ('d'). Extend freely.
REQUEST_PGNS = [
    (0xFEDA, "Software ID"),
    (0xFEEB, "Component ID"),
    (0xFDC5, "ECU ID"),
    (0xFC8E, "Control Function Functionalities"),
    (0xFECA, "DM1 active faults"),
    (0xFECB, "DM2 stored faults"),
    (0xFEDB, "ECU identification / supported?"),
    (0xFD8C, "Tank/implement info?"),
]

# ----------------------------------------------------------------------------
# J1939 / NAME helpers
# ----------------------------------------------------------------------------
def build_name(identity, mfg, ecu_inst, func_inst, function,
               veh_sys, veh_sys_inst, ind_group, arb_addr):
    """Return the 8 NAME bytes, little-endian, matching the plan's bit layout."""
    b = bytearray(8)
    # bytes 0..3: identity(21 low) + mfg(11 high)
    word = (identity & 0x1FFFFF) | ((mfg & 0x7FF) << 21)
    b[0] = word & 0xFF
    b[1] = (word >> 8) & 0xFF
    b[2] = (word >> 16) & 0xFF
    b[3] = (word >> 24) & 0xFF
    # byte4: ECU instance (bit0..2), function instance (bit3..7)
    b[4] = (ecu_inst & 0x07) | ((func_inst & 0x1F) << 3)
    # byte5: function
    b[5] = function & 0xFF
    # byte6: bit0 reserved(0), bit1..7 vehicle system
    b[6] = (veh_sys & 0x7F) << 1
    # byte7: VS instance(0..3), industry group(4..6), arbitrary-addr-capable(7)
    b[7] = (veh_sys_inst & 0x0F) | ((ind_group & 0x07) << 4) | ((arb_addr & 0x01) << 7)
    return bytes(b)


def decode_name(data):
    """Pretty string of a NAME for logging/verification."""
    if len(data) < 8:
        return "(short)"
    word = data[0] | data[1] << 8 | data[2] << 16 | data[3] << 24
    identity = word & 0x1FFFFF
    mfg = (word >> 21) & 0x7FF
    func = data[5]
    vs = (data[6] >> 1) & 0x7F
    ig = (data[7] >> 4) & 0x07
    aac = (data[7] >> 7) & 0x01
    return f"mfg={mfg} func={func} VS={vs} IG={ig} AAC={aac} id={identity}"


def classify_frame(aid):
    """Human-readable J1939 class of an arbitration ID, for live display/log."""
    pf  = (aid >> 16) & 0xFF
    ps  = (aid >> 8) & 0xFF
    sa  = aid & 0xFF
    if pf == 0xE8:                       return f"ACK/NACK(SA{sa:02X})"
    if pf == 0xEE:                       return f"AddrClaim(SA{sa:02X})"
    if pf == 0xEA:                       return f"Request->{ps:02X}(SA{sa:02X})"
    if pf == 0xEB:                       return f"TP.DT(SA{sa:02X})"
    if pf == 0xEC:                       return f"TP.CM(SA{sa:02X})"
    if pf == 0xEF:                       return f"PropA {sa:02X}->{ps:02X}"   # command channel!
    if pf == 0xFE and ps == 0xCA:        return f"DM1-fault(SA{sa:02X})"
    if pf == 0xFF:                       return f"PropB FF{ps:02X}(SA{sa:02X})"
    if pf == 0xFD and JOY_PS_LOW <= ps <= JOY_PS_HIGH:
                                         return f"Joystick FD{ps:02X}(SA{sa:02X})"
    pgn = (pf << 8) if pf < 0xF0 else ((pf << 8) | ps)
    return f"PGN{pgn:04X}(SA{sa:02X})"


def is_joystick_id(aid):
    """True if arbitration ID is in the 0xFDD6..0xFDDB joystick block."""
    pf = (aid >> 16) & 0xFF
    ps = (aid >> 8) & 0xFF
    return pf == 0xFD and JOY_PS_LOW <= ps <= JOY_PS_HIGH


def joy_reference(data):
    """
    REFERENCE overlay for the SAE J1939 Basic Joystick Message (BJM1, PGN 64982),
    per the Danfoss JS6000 manual. CAT may deviate (observed priority 6), so this
    is a sanity hint only -- TRUST THE EMPIRICAL byte-change decoder, not this.

    JS6000 table (verify against your manual / J1939 Digital Annex):
      byte0 bit0..1 : X-axis neutral status   (2-bit)
      byte0 bit2..3 : X-axis left/negative    (2-bit)
      byte0 bit4..5 : X-axis right/positive   (2-bit)
      X position    : 10-bit, byte0 bit6..7 (LSBs) + byte1 (MSBs)
      byte4 bit4..5 : Y-axis detent status
    """
    if len(data) < 2:
        return ""
    b0, b1 = data[0], data[1]
    x_neutral = b0 & 0x03
    x_neg     = (b0 >> 2) & 0x03
    x_pos     = (b0 >> 4) & 0x03
    x_pos10   = ((b0 >> 6) & 0x03) | (b1 << 2)      # 10-bit, LSBs in byte0 bit6..7
    return (f"[ref? Xpos10={x_pos10:4d} neut={x_neutral} "
            f"neg={x_neg} pos={x_pos}]")


# fixed arbitration IDs, parameterised by OUR_SA
def claim_id():  return 0x18EE0000 | (0xFF << 8) | OUR_SA   # Address Claimed, global
def fddb_id():   return 0x18FD0000 | (0xDB << 8) | OUR_SA   # our 0xFDDB broadcast
def request_id(dest): return 0x18EA0000 | (dest << 8) | OUR_SA


def pgn_broadcast_frames(pgn, payload, sa):
    """
    Build CAN frames to broadcast a PGN's data from `sa`.
    <=8 bytes -> one direct frame; >8 bytes -> J1939 BAM (TP.CM + TP.DT packets).
    Returns (list_of (arb_id, data_bytes), is_bam).
    """
    payload = bytes(payload)
    pf = (pgn >> 8) & 0xFF
    ps = pgn & 0xFF
    if len(payload) <= 8:
        if pf < 0xF0:                      # PDU1 -> broadcast to global 0xFF
            aid = 0x18000000 | (pf << 16) | (0xFF << 8) | sa
        else:                              # PDU2 -> PS is group extension
            aid = 0x18000000 | (pf << 16) | (ps << 8) | sa
        return [(aid, payload + b"\xFF" * (8 - len(payload)))], False
    # --- BAM multipacket ---
    n = (len(payload) + 6) // 7
    cm_id = (BAM_PRIORITY << 26) | (0xEC << 16) | (0xFF << 8) | sa   # TP.CM, global
    cm = bytes([0x20,                                   # control = BAM
                len(payload) & 0xFF, (len(payload) >> 8) & 0xFF,
                n, 0xFF,
                pgn & 0xFF, (pgn >> 8) & 0xFF, (pgn >> 16) & 0xFF])
    frames = [(cm_id, cm)]
    dt_id = (BAM_PRIORITY << 26) | (0xEB << 16) | (0xFF << 8) | sa   # TP.DT, global
    for i in range(n):
        chunk = payload[i * 7:(i + 1) * 7]
        chunk = chunk + b"\xFF" * (7 - len(chunk))
        frames.append((dt_id, bytes([i + 1]) + chunk))
    return frames, True

NAME_BYTES = build_name(NAME_IDENTITY, NAME_MFG, NAME_ECU_INST, NAME_FUNC_INST,
                        NAME_FUNCTION, NAME_VEH_SYS, NAME_VEH_SYS_I,
                        NAME_IND_GROUP, NAME_ARB_ADDR)

MACHINE_FDDB_ID = 0x18FD0000 | (0xDB << 8) | MACHINE_SA     # 0x18FDDBA1


# ----------------------------------------------------------------------------
# Bus handling
# ----------------------------------------------------------------------------
def open_bus(active):
    """Open the PCAN channel. active=False => hardware listen-only (no ACK)."""
    state = can.bus.BusState.ACTIVE if active else can.bus.BusState.PASSIVE
    return can.Bus(interface="pcan", channel=CHANNEL,
                   bitrate=BITRATE, state=state, receive_own_messages=False)


def main():
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(LOG_DIR, f"cat_probe_{stamp}.csv")
    logf = open(log_path, "w", newline="", encoding="utf-8")
    writer = csv.writer(logf)
    writer.writerow(["iso_time", "rel_s", "hw_ts", "dir", "id_hex", "ext", "dlc",
                     "data_hex", "tx_byte2", "note"])

    print("=" * 70)
    print(" CAT D3 implement probe  (J1939 / ISO 11783)")
    print("=" * 70)
    print(f" channel   : {CHANNEL} @ {BITRATE} bit/s, extended IDs")
    print(f" our SA    : 0x{OUR_SA:02X}   NAME: {decode_name(NAME_BYTES)}")
    print(f" claim ID  : 0x{claim_id():08X}   fddb ID: 0x{fddb_id():08X}")
    print(f" watching  : machine 0xFDDB = 0x{MACHINE_FDDB_ID:08X}")
    print(f" log file  : {log_path}")
    print("-" * 70)
    print(" Starting LISTEN-ONLY. Keys: a=arm  ESC=abort  n/p=byte2 +/-  "
          "x=sweep  r=reset  h=help  q=quit")
    print("-" * 70)

    try:
        bus = open_bus(active=False)
    except Exception as e:
        print(f"\n!! Could not open {CHANNEL}: {e}")
        print("   Check the dongle, the channel name, and that PCAN-View is closed.")
        logf.close()
        return

    t0 = time.monotonic()
    armed = False
    sweeping = False
    byte2 = FDDB_TEMPLATE[2]
    next_fddb = 0.0
    next_sweep = 0.0
    seen_ids = set()
    last_machine_byte2 = None
    joy_decode = False          # TEST C live joystick decoder on/off
    joy_last = {}               # aid -> last 8 data bytes (for change detection)
    joy_rest = {}               # aid -> captured rest/center baseline
    show_rate = True            # per-second frames/s readout
    rate_t0 = t0                # last rate tick
    rate_total = 0              # all frames since last tick
    rate_target = 0             # machine 0xFDDB frames since last tick
    rate_err = 0                # error frames since last tick
    name_sweeping = False       # TEST B: auto-step function + re-claim
    next_name = 0.0
    announce = ANNOUNCE
    next_announce = 0.0
    campaign_on = False         # GRAND CAMPAIGN running
    campaign_idx = 0
    campaign_list = []          # list of (func, ig, vs, byte2)
    next_combo = 0.0
    bam_pending = []            # queued (arb_id, data) frames for the CFF announce
    bam_next = 0.0
    baseline_learned = False
    baseline_until = t0 + 3.0   # first 3 s: learn the quiet bus, don't shout "new"

    def log(direction, msg, note=""):
        writer.writerow([
            dt.datetime.now().isoformat(timespec="milliseconds"),
            f"{time.monotonic() - t0:.3f}",
            f"{getattr(msg, 'timestamp', 0.0):.6f}",
            direction,
            f"{msg.arbitration_id:08X}",
            int(msg.is_extended_id),
            msg.dlc,
            msg.data.hex().upper(),
            f"{byte2:02X}" if armed else "",
            note,
        ])

    def send(arb_id, data, note):
        if not armed:
            return
        m = can.Message(arbitration_id=arb_id, is_extended_id=True,
                        data=bytes(data))
        try:
            bus.send(m)
            log("TX", m, note)
        except Exception as e:
            print(f"  [tx error] {e}")

    # --- live NAME state (TEST B) ---
    cur_func = NAME_FUNCTION
    cur_ig   = NAME_IND_GROUP
    cur_vs   = NAME_VEH_SYS

    def cur_name():
        return build_name(NAME_IDENTITY, NAME_MFG, NAME_ECU_INST, NAME_FUNC_INST,
                          cur_func, cur_vs, NAME_VEH_SYS_I, cur_ig, NAME_ARB_ADDR)

    def reclaim(reason):
        nm = cur_name()
        send(claim_id(), nm, f"address-claim ({reason})")
        print(f"  claim SA0x{OUR_SA:02X}  func={cur_func} IG={cur_ig} VS={cur_vs}"
              f"  NAME={nm.hex().upper()}  [{reason}]")

    def set_combo(combo, reason):
        nonlocal cur_func, cur_ig, cur_vs, byte2
        cur_func, cur_ig, cur_vs, byte2 = combo
        reclaim(reason)

    def announce_frames():
        # SPECULATIVE single-frame identity broadcasts; machine may ignore.
        sa = OUR_SA
        return [
            (0x18FE0000 | (0xDA << 8) | sa, b"\x01CAT*"),   # Software ID (FEDA)
            (0x18FE0000 | (0xEB << 8) | sa, b"CAT*IMP*"),   # Component ID (FEEB)
        ]

    def interrogate():
        # 1) global Address-Claim request: force EVERY ECU to announce its NAME
        send(request_id(0xFF), bytes([0x00, 0xEE, 0x00]),
             "req AddrClaim (global enumerate)")
        print(f"  --> GLOBAL Address-Claim request (enumerate every ECU)")
        # 2) ask A1 for each identity / capability PGN
        for pgn, name in REQUEST_PGNS:
            send(request_id(MACHINE_SA),
                 bytes([pgn & 0xFF, (pgn >> 8) & 0xFF, (pgn >> 16) & 0xFF]),
                 f"req 0x{pgn:04X} {name}")
        print(f"  --> requested {len(REQUEST_PGNS)} PGNs from 0x{MACHINE_SA:02X}; "
              f"watch for replies / ACK-NACK below")

    def arm():
        nonlocal bus, armed, next_fddb
        if armed:
            return
        try:
            bus.shutdown()
            bus = open_bus(active=True)
        except Exception as e:
            print(f"  !! could not go ACTIVE: {e}")
            bus = open_bus(active=False)
            return
        armed = True
        next_fddb = 0.0
        print(f"\n*** TX ARMED *** claiming 0x{OUR_SA:02X}, 0xFDDB byte2=0x{byte2:02X}")
        reclaim("arm")

    def abort(reason="ESC"):
        nonlocal bus, armed, sweeping, name_sweeping, campaign_on
        if armed:
            armed = False
            sweeping = False
            name_sweeping = False
            campaign_on = False
            try:
                bus.shutdown()
                bus = open_bus(active=False)
            except Exception as e:
                print(f"  !! reopen passive failed: {e}")
            print(f"\n*** TX ABORTED ({reason}) *** back to listen-only.")

    def show_help():
        print("  a=arm  ESC=abort  f=rate-readout")
        print("  TEST A (0xFDDB): n/p=byte2 +/-   x=byte2 auto-sweep")
        print("  TEST B (NAME):   [ ]=function -/+   g=IG 2<>3   v=VS 0<>1   "
              "b=auto NAME sweep")
        print("  d=interrogate A1 (enumerate bus + ask what PGNs it supports)")
        print("  k=broadcast our Control Function Functionalities (PGN 0xFC8E, BAM)")
        print("  s=GRAND campaign   i=announce mode   j=joystick-decode   "
              "c=capture rest baseline")
        print("  r=reset-newID  h=help  q=quit")

    show_help()
    running = True
    while running:
        # ---- keyboard ----
        if msvcrt.kbhit():
            ch = msvcrt.getwch()
            if ch == "\x1b":            # ESC
                abort("ESC")
            elif ch in ("a", "A"):
                arm()
            elif ch in ("n", "N"):
                byte2 = FDDB_BYTE2_MIN if byte2 >= FDDB_BYTE2_MAX else byte2 + 1
                print(f"  byte2 -> 0x{byte2:02X}")
            elif ch in ("p", "P"):
                byte2 = FDDB_BYTE2_MAX if byte2 <= FDDB_BYTE2_MIN else byte2 - 1
                print(f"  byte2 -> 0x{byte2:02X}")
            elif ch in ("x", "X"):
                sweeping = not sweeping
                next_sweep = time.monotonic() + SWEEP_DWELL_S
                print(f"  auto-sweep {'ON' if sweeping else 'OFF'}")
            elif ch in ("j", "J"):
                joy_decode = not joy_decode
                print(f"  joystick decode {'ON' if joy_decode else 'OFF'} "
                      f"(block 0x{JOY_PS_LOW:02X}..0x{JOY_PS_HIGH:02X})")
            elif ch in ("c", "C"):
                joy_rest = dict(joy_last)
                print(f"  rest/center baseline captured for "
                      f"{len(joy_rest)} joystick ID(s). Now move ONE axis.")
            elif ch in ("r", "R"):
                seen_ids.clear()
                baseline_until = time.monotonic() + 3.0
                baseline_learned = False
                print("  new-ID table reset; re-learning baseline (3 s)...")
            elif ch in ("f", "F"):
                show_rate = not show_rate
                print(f"  rate readout {'ON' if show_rate else 'OFF'}")
            elif ch == "]":
                cur_func = NAME_FUNC_MIN if cur_func >= NAME_FUNC_MAX else cur_func + 1
                reclaim("func+") if armed else print(f"  func={cur_func} (arm to claim)")
            elif ch == "[":
                cur_func = NAME_FUNC_MAX if cur_func <= NAME_FUNC_MIN else cur_func - 1
                reclaim("func-") if armed else print(f"  func={cur_func} (arm to claim)")
            elif ch in ("g", "G"):
                cur_ig = 3 if cur_ig == 2 else 2
                reclaim("IG toggle") if armed else print(f"  IG={cur_ig} (arm to claim)")
            elif ch in ("v", "V"):
                cur_vs = 0 if cur_vs == 1 else 1
                reclaim("VS toggle") if armed else print(f"  VS={cur_vs} (arm to claim)")
            elif ch in ("b", "B"):
                name_sweeping = not name_sweeping
                next_name = time.monotonic() + NAME_SWEEP_DWELL_S
                print(f"  NAME sweep (func {NAME_FUNC_MIN}..{NAME_FUNC_MAX}) "
                      f"{'ON' if name_sweeping else 'OFF'}"
                      f"{'' if armed else '  -- arm first!'}")
            elif ch in ("i", "I"):
                announce = not announce
                print(f"  announce mode {'ON' if announce else 'OFF'} (speculative)")
            elif ch in ("d", "D"):
                if armed:
                    print("  INTERROGATE: enumerating bus + asking A1 what it supports...")
                    interrogate()
                else:
                    print("  arm first ('a') to send requests.")
            elif ch in ("k", "K"):
                if armed:
                    frames, is_bam = pgn_broadcast_frames(CFF_PGN, CFF_PAYLOAD, OUR_SA)
                    bam_pending = list(frames)
                    bam_next = 0.0
                    how = f"BAM, {len(frames)} frames" if is_bam else "single frame"
                    print(f"  CFF announce: broadcasting PGN 0x{CFF_PGN:04X} "
                          f"({len(CFF_PAYLOAD)} bytes, {how})...")
                else:
                    print("  arm first ('a') to broadcast the CFF announce.")
            elif ch in ("s", "S"):
                campaign_on = not campaign_on
                if campaign_on:
                    campaign_list = [(f, ig, vs, b2)
                                     for f in CAMPAIGN_FUNCS
                                     for ig in CAMPAIGN_IGS
                                     for vs in CAMPAIGN_VSS
                                     for b2 in CAMPAIGN_BYTE2]
                    campaign_idx = max(0, min(CAMPAIGN_START, len(campaign_list)))
                    next_combo = 0.0
                    name_sweeping = sweeping = False
                    remaining = len(campaign_list) - campaign_idx
                    mins = remaining * CAMPAIGN_DWELL_S / 60.0
                    resume = f" (resuming at {campaign_idx})" if campaign_idx else ""
                    print(f"  CAMPAIGN start: {remaining} combos left x "
                          f"{CAMPAIGN_DWELL_S}s ~= {mins:.1f} min{resume}"
                          + ("" if armed else "   -- ARM FIRST with 'a'!"))
                else:
                    print(f"  CAMPAIGN stopped at {campaign_idx}/{len(campaign_list)}.")
            elif ch in ("h", "H"):
                show_help()
            elif ch in ("q", "Q"):
                running = False

        now = time.monotonic()

        # ---- auto-sweep ----
        if armed and sweeping and now >= next_sweep:
            if byte2 >= FDDB_BYTE2_MAX:
                if SWEEP_ONESHOT:
                    sweeping = False
                    print(f"  [sweep] reached 0x{FDDB_BYTE2_MAX:02X} - one pass "
                          f"done, stopped (held at 0x{byte2:02X}).")
                else:
                    byte2 = FDDB_BYTE2_MIN
                    next_sweep = now + SWEEP_DWELL_S
                    print(f"  [sweep] wrap -> byte2=0x{byte2:02X}")
            else:
                byte2 += 1
                next_sweep = now + SWEEP_DWELL_S
                print(f"  [sweep] byte2 -> 0x{byte2:02X}")

        # ---- TEST B: auto NAME sweep (step function, re-claim) ----
        if armed and name_sweeping and now >= next_name:
            if cur_func >= NAME_FUNC_MAX:
                name_sweeping = False
                print(f"  [NAME sweep] reached func {NAME_FUNC_MAX} - done.")
            else:
                cur_func += 1
                reclaim("sweep")
            next_name = now + NAME_SWEEP_DWELL_S

        # ---- GRAND CAMPAIGN: step through every combo ----
        if armed and campaign_on and now >= next_combo:
            if campaign_idx >= len(campaign_list):
                campaign_on = False
                print("  CAMPAIGN complete - swept all combos, no reaction. "
                      "Widen the ranges or try announce mode ('i').")
            else:
                set_combo(campaign_list[campaign_idx],
                          f"camp {campaign_idx+1}/{len(campaign_list)} "
                          f"b2=0x{campaign_list[campaign_idx][3]:02X}")
                campaign_idx += 1
                next_combo = now + CAMPAIGN_DWELL_S

        # ---- periodic 0xFDDB ----
        if armed and now >= next_fddb:
            data = list(FDDB_TEMPLATE)
            data[2] = byte2
            send(fddb_id(), data, "fddb")
            next_fddb = now + FDDB_PERIOD_S

        # ---- optional announce (speculative identity broadcasts) ----
        if armed and announce and now >= next_announce:
            for aid, payload in announce_frames():
                send(aid, payload, "announce")
            next_announce = now + ANNOUNCE_PERIOD_S

        # ---- CFF announce: pump queued BAM frames with inter-packet gap ----
        if armed and bam_pending and now >= bam_next:
            aid, data = bam_pending.pop(0)
            send(aid, data, "cff-announce")
            bam_next = now + BAM_GAP_S

        # ---- drain rx ----
        reacted_now = False
        while True:
            msg = bus.recv(timeout=0.0)
            if msg is None:
                break
            rate_total += 1
            # error / status frames: count + log, don't treat as data
            if getattr(msg, "is_error_frame", False):
                rate_err += 1
                log("RX", msg, "ERROR-FRAME")
                continue
            aid = msg.arbitration_id
            if aid == MACHINE_FDDB_ID:
                rate_target += 1

            # baseline-learning window: record IDs quietly
            if now < baseline_until:
                seen_ids.add(aid)
                log("RX", msg, "baseline")
                continue
            if not baseline_learned:
                baseline_learned = True
                print(f"  baseline learned: {len(seen_ids)} IDs on the bus.")

            note = ""
            cls = classify_frame(aid)
            # tag anything that is NOT the known A1 joystick heartbeat
            if aid != MACHINE_FDDB_ID:
                note = cls
            # (1) new ID?
            if aid not in seen_ids:
                seen_ids.add(aid)
                note = (note + " NEW-ID") if note else "NEW-ID"
                if aid != MACHINE_FDDB_ID:
                    reacted_now = True
                hot = "  <== WATCH" if (cls.startswith("PropA") or
                      cls.startswith("PropB") or "21" in cls or "27" in cls) else ""
                print(f"  >>> NEW ID 0x{aid:08X}  {cls}  "
                      f"data={msg.data.hex().upper()}  (tx byte2=0x{byte2:02X}){hot}")

            # (2) machine 0xFDDB byte2 change?
            if aid == MACHINE_FDDB_ID and len(msg.data) > 2:
                b2 = msg.data[2]
                if b2 != last_machine_byte2:
                    if last_machine_byte2 is not None:
                        note = (note + " " if note else "") + "A1-BYTE2-CHANGE"
                        reacted_now = True
                        print(f"  >>> 0x18FDDBA1 byte2: "
                              f"0x{last_machine_byte2:02X} -> 0x{b2:02X}  "
                              f"(our tx byte2=0x{byte2:02X})")
                    last_machine_byte2 = b2

            # (3) request addressed to us?
            pf = (aid >> 16) & 0xFF
            ps = (aid >> 8) & 0xFF
            src = aid & 0xFF
            if pf == 0xEA and ps == OUR_SA and len(msg.data) >= 3:
                req_pgn = msg.data[0] | msg.data[1] << 8 | msg.data[2] << 16
                note = (note + " " if note else "") + f"REQ->us pgn=0x{req_pgn:04X}"
                reacted_now = True
                print(f"  >>> request to 0x{OUR_SA:02X} from 0x{src:02X} "
                      f"for PGN 0x{req_pgn:04X}")
                if req_pgn == 0xEE00 and armed:
                    reclaim("on request")

            # (3b) Acknowledgment (PGN 0xE800): A1's ACK/NACK to our requests
            if pf == 0xE8 and len(msg.data) >= 8:
                ctrl = msg.data[0]
                ack_pgn = msg.data[5] | msg.data[6] << 8 | msg.data[7] << 16
                names = {0: "ACK", 1: "NACK", 2: "ACCESS-DENIED", 3: "CANNOT-RESPOND"}
                cname = names.get(ctrl, f"ctrl{ctrl}")
                note = (note + " " if note else "") + f"{cname} pgn=0x{ack_pgn:04X}"
                reacted_now = True
                print(f"  >>> {cname} from 0x{src:02X} for PGN 0x{ack_pgn:04X}"
                      f"  (we asked)")

            # (4) joystick block live decoder (TEST C)
            if is_joystick_id(aid):
                cur = bytes(msg.data)
                prev = joy_last.get(aid)
                joy_last[aid] = cur
                if prev is not None and prev != cur:
                    note = (note + " " if note else "") + "JOY-CHANGE"
                    reacted_now = True
                if joy_decode and prev != cur:
                    # which bytes changed vs last frame
                    changed = [i for i in range(min(len(prev or b""), len(cur)))
                               if (prev or b"")[i] != cur[i]] if prev else list(range(len(cur)))
                    cols = " ".join(
                        (f"[{cur[i]:02X}]" if i in changed else f" {cur[i]:02X} ")
                        for i in range(len(cur)))
                    line = f"  JOY 0x{aid:08X} {cols}"
                    # delta vs captured rest baseline (reveals axis direction / buttons)
                    rest = joy_rest.get(aid)
                    if rest and len(rest) == len(cur):
                        diffs = []
                        for i in range(len(cur)):
                            if cur[i] != rest[i]:
                                d = cur[i] - rest[i]
                                xor = cur[i] ^ rest[i]
                                diffs.append(f"b{i}:{rest[i]:02X}->{cur[i]:02X}"
                                             f"(d{d:+d} ^{xor:02X})")
                        if diffs:
                            line += "  vs-rest " + " ".join(diffs)
                    ref = joy_reference(cur)
                    if ref:
                        line += "  " + ref
                    print(line)

            log("RX", msg, note)

        # ---- campaign auto-pause on reaction ----
        if campaign_on and CAMPAIGN_AUTOPAUSE and reacted_now:
            campaign_on = False
            print("\n" + "!" * 62)
            print(f"  CAMPAIGN AUTO-PAUSED - machine reacted at combo "
                  f"func={cur_func} IG={cur_ig} VS={cur_vs} byte2=0x{byte2:02X}")
            print("  TX still armed, NAME held here. Check the log / display; "
                  "ESC for passive.")
            print("!" * 62)

        # ---- per-second rate readout ----
        if now - rate_t0 >= 1.0:
            if show_rate and rate_total:
                errtag = f"  ERR={rate_err}" if rate_err else ""
                print(f"  [rate] bus={rate_total:5d}/s  "
                      f"A1.FDDB={rate_target:5d}/s{errtag}  "
                      f"(tx {'armed b2=0x%02X' % byte2 if armed else 'listen-only'})")
            rate_t0 = now
            rate_total = rate_target = rate_err = 0

        time.sleep(0.002)

    # ---- shutdown ----
    abort("quit")
    try:
        bus.shutdown()
    except Exception:
        pass
    logf.close()
    print(f"\nLog written: {log_path}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n(interrupted)")
