# Publishing your own demo implement, step by step

For anyone who has, or is building, an ISOBUS controller on AgIsoStack++ and wants others to try it on their own PC without a board. The result is an exe that connects to the terminal and the tractor of the [try-at-home package](https://gunicsba.github.io/ISOBUS/try_at_home.html).

**What you need:** a Windows PC, Git, CMake, Visual Studio with C++, Python and a GitHub account. Claude Code can do most of the steps.

## 1. Try the finished package
Download the package and start one of its implements. This shows what you are aiming for, and that your PC, the hub and the terminal work.

## 2. Check what you may publish
- Have a `LICENSE` file in the repository. Without a licence, others may not pass your program on.
- If you started from someone else's code, check its licence. If it has none, ask the author.
- With GPL code, the exact source code must be available along with the exe.
- Keep passwords, customer data and text copied from the ISO standard out of the repository. Check old commits too.

## 3. Separate the control logic from the board
The control logic should not use a pin, a relay or a sensor directly. The board only gives inputs and takes outputs. The same code then runs on the PC and on the board, and the demo really shows your controller.

## 4. Make the PC program
Copy the [CLAUDE.md template](CLAUDE.md), [agisostack.md](agisostack.md) and [testing.md](testing.md) into your project, then give Claude the [ready-made prompt](../proba_csomag/PROMPT.md) (in Hungarian, Claude understands it). The program needs:
- `--interface 127.0.0.1:30004`: where it reaches the bus
- `--speed 8`: speed without a tractor
- simulated sensors that follow the outputs of the controller
- a single exe, with nothing else to install

## 5. Give it its own identity
The ISOBUS NAME must be unique, or it conflicts with another implement. Do not use another company's manufacturer code. The port needs no arrangement: every port of the hub is the same bus and takes any number of programs.

## 6. Test it
In the order of [testing.md](testing.md): control logic, screens, automatic bus test, then a real terminal. Calculate what you should see first, and compare it with what you measure. Also try it together with another implement, and on a PC without development tools.

## 7. Describe honestly what it does
Put in the README:
- one sentence about the machine, and a real screenshot
- how to start it, and the language of the screens
- what is simulated
- what you tested and what you did not: on a PC, on the bench, on a real machine
- that it is not a certified product and comes without warranty

## 8. Publish it
1. Run the build and the tests in GitHub Actions too.
2. Make a GitHub release: the exe, the licence, and the commit it was built from.
3. Download the release yourself and start that one, not the one you built locally.
4. Windows may warn about an unsigned exe. Mention this in the description.

## 9. Show it
- Post it in the ["Using AgIsoStack++ in your project?" thread](https://github.com/Open-Agriculture/AgIsoStack-plus-plus/discussions/1035): what it is, a picture, a link.
- To get it into the try-at-home package, open a pull request in the [gunicsba.github.io](https://github.com/gunicsba/gunicsba.github.io) repository. It needs an entry in [`csomag.json`](../proba_csomag/csomag.json) (repository, commit, program, licence), a bat file each in [`files/hu` and `files/en`](../proba_csomag/files), and a line each in `OLVASS_EL.txt` and `README.txt`.

## Checklist
- [ ] there is a licence, and those of the code you used allow this
- [ ] no passwords, customer data or text of the standard in the repository
- [ ] unique NAME
- [ ] the tests pass in CI too
- [ ] tried on a real terminal, at several speeds
- [ ] starts on a PC without development tools
- [ ] the description says what is simulated and what is untested
- [ ] the release says which commit it was built from
