# MIDI 3 — `.mec` firmware container format

Part of the [Müller-Elektronik MIDI 3 firmware notes](MIDI3_README.md).

Status: **verified** on all 6 files (Sprayer V07.10.05.33, Hoeing V01.03.00.13). There is **no encryption,
compression or signature**.

## Record chain

```
+0  u32  magic       AB CD 00 01
+4  u8   type
+5  u32  length (BE) record length excluding the 2-byte CRC
...      body
+len u16 CRC-16/XMODEM (BE), over the whole record (poly 0x1021, init 0)
```

403 of 418 records verify. The 15 unchecked are type-9 command records whose length encoding differs.

| type | meaning |
|---|---|
| 1 | global header: GUID @0x0B, version @0x54 (`07 0A 05 21` = 7.10.5.33), build date @0x5A (d, m, yyyy BE, h, m, s), **whitelist of ME item numbers** (e.g. 3032245601 = SPRAYER-Controller MIDI 3.0), free text |
| 2 | data block: `addr u32 BE @21`, `len u32 BE @25`, source path @29, header length 114; then `len` bytes |
| 3 | erase flash sector at address |
| 4 / 5 | target select / sequence step |
| 9 | text command, e.g. `CheckCRC0x0C800000 2187584 0xDDAFDA4D` (the CRC32 variant is **not identified**: not zlib, not STM32 HW CRC) |

A `.mec` is a **flashing script**:
1. updater app
2. slave MCU firmware
3. factory parameter blocks
4. VT object pools / DDOP templates (external flash)
5. main app

## `$IOP` fragment container (VT pools and DDOP template)

Used inside the external-flash images: `?? ?? ?? ?? '$IOP' u32 total u32 alloc`, then repeated
`char name[8] ('U' + 7 chars), u32 len, u32 alloc, body[alloc]`.
- VT pools: one common fragment (`..XA`), image fragments (`..X1..`), and 27 language fragments (`..EN`,
  `..DE`, …).
- DDOP template (`ISO_TC_Profile`, 0x0C180000): `SPR_DVC`, `PRDVPMT/UK/US` (unit sets), `SPR_STD`,
  `SPR_VAR` (per section), `SPR_VA1`/`SPR_VA2` (section rate / per nozzle).
- The hoeing DDOP is the sprayer DDOP renamed `MEHoeing_1`, adding tillage depth (DDI 51/52).
