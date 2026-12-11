#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate a PCAN-Explorer transmit list for the CAT D3 implement probe.

Output line format (exactly as requested):
  ID=<decimal>x,Type=D,Length=<n>,Data=<hexbytes-no-spaces>,IDFormat=hex,Comment="..."

Sanity check built in: 0x18EAA1F9 must equal 418030073.
Run:  python gen_pcan_list.py > pcan_transmit_list.txt
"""

OUR_SA   = 0x80
MACHINE  = 0xA1

# ---- same NAME builder as the probe script ----
def build_name(identity, mfg, ecu_inst, func_inst, function,
               veh_sys, veh_sys_inst, ind_group, arb_addr):
    b = bytearray(8)
    word = (identity & 0x1FFFFF) | ((mfg & 0x7FF) << 21)
    b[0] = word & 0xFF; b[1] = (word >> 8) & 0xFF
    b[2] = (word >> 16) & 0xFF; b[3] = (word >> 24) & 0xFF
    b[4] = (ecu_inst & 0x07) | ((func_inst & 0x1F) << 3)
    b[5] = function & 0xFF
    b[6] = (veh_sys & 0x7F) << 1
    b[7] = (veh_sys_inst & 0x0F) | ((ind_group & 0x07) << 4) | ((arb_addr & 0x01) << 7)
    return bytes(b)

def line(arb_id, data, comment):
    hexdata = bytes(data).hex().upper()
    return (f'ID={arb_id}x,Type=D,Length={len(data)},Data={hexdata},'
            f'IDFormat=hex,Comment="{comment}"')

def claim_id():        return 0x18EE0000 | (0xFF << 8) | OUR_SA
def fddb_id():         return 0x18FD0000 | (0xDB << 8) | OUR_SA
def request_id(dest):  return 0x18EA0000 | (dest << 8) | OUR_SA

def main():
    # sanity check from the spec
    assert 0x18EAA1F9 == 418030073, "ID math broken"

    out = []
    out.append("; === CAT D3 implement probe - PCAN-Explorer transmit list ===")
    out.append("; Extended (29-bit) IDs, 250 kbit/s. ID shown in decimal with 'x' suffix.")
    out.append("; SAFETY: start listen-only; implement/boom lowered; one key = abort.")
    out.append(";")

    # --- TEST A: A1-identical Address Claim on SA 0x80 ---
    name_a = build_name(0x1ABCDE, 8, 0, 0, 129, 1, 0, 2, 0)
    out.append("; --- TEST A: Address Claim (NAME identical class to A1: mfg8 func129 VS1 IG2) ---")
    out.append(line(claim_id(), name_a, "AddrClaim SA80 mfg8 func129 VS1 IG2"))
    out.append(";")

    # --- TEST A: 0xFDDB byte2 sweep 0x00..0x0F ---
    out.append("; --- TEST A: 0x18FDDB80 byte2 sweep 0x00..0x0F (rest FF, like A1) ---")
    for b2 in range(0x00, 0x10):
        data = [0xFF, 0xFF, b2, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF]
        out.append(line(fddb_id(), data, f"FDDB byte2=0x{b2:02X}"))
    out.append(";")

    # --- Four identification requests from 0x80 to A1 ---
    out.append("; --- Identification requests (PGN EA00) from SA80 to A1 ---")
    reqs = [(0xFEDA, "Request Software ID FEDA"),
            (0xFEEB, "Request Component ID FEEB"),
            (0xFDC5, "Request ECU ID FDC5"),
            (0xFC8E, "Request FC8E Functionalities")]
    for pgn, cmt in reqs:
        data = [pgn & 0xFF, (pgn >> 8) & 0xFF, (pgn >> 16) & 0xFF]
        out.append(line(request_id(MACHINE), data, cmt))
    out.append(";")

    # --- TEST B: NAME variants (focused set; extend as needed) ---
    out.append("; --- TEST B: NAME variants (function x IG x VS). Extend func to 128..255 as needed. ---")
    for func in (128, 129, 130, 131, 132, 133):
        for ig in (2, 3):
            for vs in (0, 1):
                nm = build_name(0x1ABCDE, 8, 0, 0, func, vs, 0, ig, 0)
                out.append(line(claim_id(), nm,
                                f"AddrClaim SA80 mfg8 func{func} VS{vs} IG{ig}"))

    print("\n".join(out))

if __name__ == "__main__":
    main()
