# AgIsoStack++ notes

Checked against commit `7518c62` (December 2026). Names can change, so look them up in the headers of the version your project uses. More: [documentation](https://isobus-plus-plus.readthedocs.io), and the `examples` folder of the [repository](https://github.com/Open-Agriculture/AgIsoStack-plus-plus).

## New implement

Start from [AgIsoImplementBase](https://github.com/gunicsba/AgIsoImplementBase) instead of an empty project: it does the address claim, diagnostics, device description, section control and safe state. Copy its `template` folder. For a machine that uses it already, `CHANGES.md` there tells how to move to a newer version.

## Version

- Pin an exact commit in `FetchContent` or `platformio.ini`, never a branch.
- Changing the version is its own task: read what changed, rebuild everything, and test on a terminal again.

## Identity on the bus

- Every device needs its own NAME. Two devices with the same NAME conflict, so give each virtual implement a different identity number.
- Do not use another company's manufacturer code. The examples of the stack use 1407.
- Keep the NAME the same between starts. Terminals and task controllers recognise the implement by it.

## Virtual terminal

- **Change the version label whenever the object pool changes.** The terminal stores pools under this label and otherwise loads the old one.
- Keep object IDs stable. Saved AUX-N assignments refer to them. Add new objects at the end.
- The stack scales the pool only if you call `set_object_pool_scaling()` with the size it was designed for.
- Send a value only when it changes. `VirtualTerminalClientUpdateHelper` does this for you.
- Handle key release and "aborted" too, not only the press. A held key must stop acting when the connection is lost.
- After a reconnect, send every value and the active mask again.
- Say which VT version the pool needs, and avoid newer objects if older terminals matter.

## Speed and Task Controller

- Decide the order of speed sources, and what happens when the signal times out.
- A stopped tractor and a missing speed signal are different states. Show them differently.
- Check the units of every DDI. Rates and working widths are integers in small units, such as mm.
- The structure label must change when the device description changes, for the same reason as at the pool.

## PC build

- For a bus over TCP, set `CAN_DRIVER` to `ProemionCANlink`. It is in the stack since December 2026.
- Callbacks may run on another thread than your control loop. Protect shared data.
- With Visual Studio, `/utf-8` keeps accented strings right, and `/MT` makes an exe that needs no separate runtime.

## Contributing to the stack

- Follow its `CONTRIBUTING.md`: C++11 only, `snake_case` functions, constants on the left of `==`, Doxygen comments.
- Run `clang-format` and `cmake-format` before a push.
- Run its tests with `ctest`, not as one executable. The tests expect a separate process each.
