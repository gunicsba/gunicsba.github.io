# MIDI 3 — Hardware and memory map (MIDI 3.0 job computer)

Part of the [Müller-Elektronik MIDI 3 firmware notes](MIDI3_README.md).

| item | finding | how |
|---|---|---|
| Main MCU | **STM32F42x/F43x, 2 MB dual-bank flash** | erase list matches the F42x sector layout (16K×4, 64K, 128K… in both banks) |
| App base | `0x08008000` (bootloader below, not in the files) | vector table: SP `0x20015760`, Reset `0x080081C5` |
| SRAM | `0x20000000`… (globals around `0x20017xxx`) | |
| **External SDRAM** (FMC) | `0xC0000000`…; NV config struct at **`0xC0154ECC`** | literal pools |
| External SPI NOR | addressed as `0x0C000000`…, 64 KB erase blocks: VT pools @`0x0C800000`, DDOP template @`0x0C180000`, slave fw staging @`0x0C018000` | `.mec` records |
| Slave MCU | second STM32; app linked at `0x08018000` | vector table |
| FRAM | 16 KB, wiped by ECU2 update (`Fram_erase_16k.bin` @`0xFF000000`) | |
| CAN | firmware logs CAN0/CAN1/CAN2 | strings |
| Compiler | Keil/ARMCC style (`Objects/` paths), **soft-float** (no FPU use) | `__aeabi_*` helpers |

ECU2 (secondary job computer) runs a different app: `WS_IO_1` (sprayer) / `WS_F2` (hoeing).
The hoeing ECU1 app is literally named `ECU_MIDI_3_ISO_Spraying_App`: the hoe is a fork of the sprayer.
