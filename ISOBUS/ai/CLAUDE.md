# [Project name]

[One sentence: which machine, which board, what it controls.] It is an ISOBUS implement built on AgIsoStack++.

- Read `docs/agisostack.md` before changing ISOBUS code, and `docs/testing.md` before testing.
- Language: code and comments in [English], talk to me in [Hungarian].

## Layout and build

| Folder | Content |
|---|---|
| `[src/core]` | Control logic. No hardware and no ISOBUS calls, so it can be tested on a PC. |
| `[src/isobus]` | VT, Task Controller, tractor data |
| `[src/board]` | Pins, outputs, sensors |
| `[host]` | PC program and tests |

- Firmware: `[pio run -e board]`
- PC program: `[cmake -S host -B build && cmake --build build --config Release]`
- Tests: `[ctest --test-dir build -C Release --output-on-failure]`

## Safety

This software moves a machine.

- Outputs are off at start, after a restart, and when the terminal, the speed signal or a needed sensor is lost.
- Never weaken a limit, a timeout or an interlock to make something work. Show me the problem instead.
- Do not flash a board or switch real outputs. I do that, next to the machine.
- Test outputs only with the hydraulics or the air shut off.

## How to work

- Read the files involved first. For anything bigger than a small fix, write a short plan and wait for my OK.
- Keep changes small: one topic per branch. Do not reformat or rename what you were not asked to touch.
- For a fault, find the cause in a log or a CAN trace before writing a fix. Do not stack workarounds.
- Check claims against the current code, not only the documentation.
- Comments: one short clause, and only where the reason is not obvious.
- Push, pull requests, releases and messages to others only when I ask.
- At the end, say what you ran and what you did not test. "It compiles" is not "it works".

## Never publish

- Text, tables or pages of the ISO 11783 standard. Cite the part and clause number, and use your own words.
- Wi-Fi and NTRIP passwords, tokens, customer names, field positions.
- Object pools or logs from someone else's machine without their permission.
