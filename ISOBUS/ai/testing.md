# Testing without hardware

From the fastest to the slowest. Go to the next step only when the previous one is good.

## 1. Control logic

Unit tests on the PC, without ISOBUS: rates, section changes, limits, timeouts, start and stop. Calculate the expected value by hand, not with the code under test.

## 2. Screens

[`vt-render`](https://github.com/Open-Agriculture/AgIsoVirtualTerminal/releases) draws every screen of an object pool, without a terminal or a bus:

```
vt-render --pool pool.iop --out screens
```

- Look at every picture: cut-off text, overlapping objects, missing accents.
- For a drawing change, compare the pictures from before and after.
- It draws the pool as it is in the file. If the program scales the pool before the upload, the real screen differs.
- To see a pool on a real terminal, drop the file on `9_iop_loader.bat` of the [try-at-home package](https://gunicsba.github.io/ISOBUS/try_at_home.html).
- Test pools: [AgIsoObjectPoolCollection](https://github.com/gunicsba/AgIsoObjectPoolCollection).

## 3. Automatic bus test

A script plays the CANlink and the terminal, starts the PC program, and checks the address claim, the answer to an address request, and that the connection to the terminal begins. Run it in CI on Windows and Linux. Example: [the virtual sprayer's pull request](https://github.com/davidbalogh92/Isobus_Esp_Sprayer/pull/3).

## 4. Real terminal, virtual machine

1. Start [`can-tcp-hub`](https://github.com/gunicsba/can-tcp-hub). Its page, http://127.0.0.1:30080, shows who is on the bus.
2. Start [AgIsoVirtualTerminal](https://github.com/Open-Agriculture/AgIsoVirtualTerminal/releases) with the Proemion CANlink driver, address `127.0.0.1`.
3. Start the virtual tractor (in the [try-at-home package](https://gunicsba.github.io/ISOBUS/try_at_home.html)) and the implement.

Write down the expected values first, then compare. For a sprayer: l/min = l/ha x km/h x m / 600.

- [ ] at least two speeds, and standing still
- [ ] each section off, then all of them
- [ ] master switch off
- [ ] terminal closed and started again
- [ ] tractor stopped: the speed signal is lost
- [ ] second start, when the terminal already has the pool stored
- [ ] another implement on the bus at the same time

If something looks wrong, check the settings first. It may be meant to work that way.

## 5. Real board, then real machine

A person does this. Try the outputs with the hydraulics or the air shut off, and have a way to stop everything by hand.

## Reporting

- Separate what was measured, what was only seen to start, and what was not tested.
- Say when data is made up. A test with invented values does not prove that a real machine behaves that way.
- If a test fails, check whether it also fails on the unchanged code.
