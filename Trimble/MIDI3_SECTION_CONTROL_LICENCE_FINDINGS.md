# MIDI 3 — SECTION-Control licence gate ("GPS switch")

Part of the [Müller-Elektronik MIDI 3 firmware notes](MIDI3_README.md).

Status: existence **verified** (strings and object pool). The decision logic was **not analysed**, on purpose.

- The firmware has no feature called "GPS switch". GPS-based switching reaches the ECU as ISOBUS TC
  SECTION-Control (see [section control DDIs](MIDI3_SECTION_CONTROL_DDI_FINDINGS.md)).
- Alarm **76-SYST**: "Not a ME Terminal. A license is required to use SECTION-Control."
- Alarm **96-SYST**: "Missing Licenses."
- The VT pool has a licence screen: "Missing licences", "Temporary license", "SECTION-Control/EDS",
  "Licence 9/10/11", "Licences reset".
- Log strings: `need licences = %x`, `General licenses reset`.

**Implication for AOG-TaskController:** with a non-Müller TC, expect SECTION-Control to require a licence on
the implement. The bench capture in the TC testdata was taken on such a setup and shows DDI 290 working, but
whether a licence was installed on that machine is unknown. Worth asking the machine owner.

How the ECU recognises a "ME terminal" was deliberately not reverse engineered. That knowledge would mostly
serve to get around the licence.
