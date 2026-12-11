#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Analyze a cat_probe_*.csv log.

Answers the three questions after an Address Claim reaction:
  1. What is the REAL inter-frame interval of the watched ID, over time?
  2. WHEN did its cadence change, and what tx_byte2 was active then?
  3. Did its PAYLOAD stop being all-FF (i.e. axes started being routed)?

Usage:
  python analyze_log.py                      # newest CSV, watches 18FDDBA1
  python analyze_log.py mylog.csv 18FDDBA1
"""
import csv, glob, os, sys

FAST_MS = 20.0   # call anything below this a "fast" cadence

def newest_csv():
    here = os.path.dirname(os.path.abspath(__file__))
    files = glob.glob(os.path.join(here, "cat_probe_*.csv"))
    if not files:
        sys.exit("no cat_probe_*.csv found next to this script")
    return max(files, key=os.path.getmtime)

def main():
    path   = sys.argv[1] if len(sys.argv) > 1 else newest_csv()
    target = (sys.argv[2] if len(sys.argv) > 2 else "18FDDBA1").upper()

    rows = []
    tcol = None   # prefer hardware timestamp if the column exists & is nonzero
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if tcol is None:
                tcol = "hw_ts" if ("hw_ts" in r and float(r.get("hw_ts") or 0)) \
                       else "rel_s"
            if r["dir"] == "RX" and r["id_hex"].upper() == target:
                rows.append((float(r[tcol]), r["data_hex"].upper(),
                             r["tx_byte2"], r["note"]))
    # normalise to start at 0
    if rows:
        base = rows[0][0]
        rows = [(t - base, d, b, n) for (t, d, b, n) in rows]
    print(f"log    : {os.path.basename(path)}")
    print(f"target : 0x{target}   frames: {len(rows)}")
    if len(rows) < 2:
        return

    # --- 1 & 2: cadence over time + transition detection ---
    span = rows[-1][0] - rows[0][0]
    ivs  = [(rows[i][0]-rows[i-1][0])*1000.0 for i in range(1, len(rows))]
    ivs_sorted = sorted(ivs)
    print(f"span   : {span:.2f} s   avg rate: {len(rows)/span:.1f} Hz")
    print(f"interval ms  min={min(ivs):.2f}  median={ivs_sorted[len(ivs)//2]:.2f}"
          f"  max={max(ivs):.2f}")

    print("\n-- transitions into FAST cadence (interval < "
          f"{FAST_MS:g} ms) --")
    prev_fast = False
    shown = 0
    for i in range(1, len(rows)):
        iv = (rows[i][0]-rows[i-1][0])*1000.0
        fast = iv < FAST_MS
        if fast and not prev_fast:
            t, data, b2, note = rows[i]
            print(f"  t={t:8.3f}s  -> {iv:6.2f} ms   tx_byte2={b2 or '--':>2}"
                  f"   data={data}   {note}")
            shown += 1
        prev_fast = fast
    if not shown:
        print("  (none)")

    # --- 3: payload changes (axes leaving FF) ---
    print("\n-- distinct payloads (first time each appears) --")
    seen = {}
    for t, data, b2, note in rows:
        if data not in seen:
            seen[data] = (t, b2)
    for data, (t, b2) in sorted(seen.items(), key=lambda kv: kv[1][0]):
        # flag non-FF in the axis bytes (everything except the known byte2 field)
        axis = [data[j:j+2] for j in range(0, len(data), 2)]
        active = [i for i, byte in enumerate(axis) if i != 2 and byte != "FF"]
        tag = f"  <-- NON-FF at byte(s) {active}" if active else ""
        print(f"  t={t:8.3f}s  tx_byte2={b2 or '--':>2}  {data}{tag}")

if __name__ == "__main__":
    main()
