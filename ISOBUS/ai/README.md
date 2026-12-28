# ISOBUS projektek Claude-dal / ISOBUS projects with Claude

Rövid szabályfájlok AI-val segített ISOBUS fejlesztéshez. A `CLAUDE.md` angol, mert a Claude-nak szól, és így más is használhatja.

Short guidance files for AI-assisted ISOBUS development.

| Fájl / File | Mire jó / What it is for |
|---|---|
| [CLAUDE.md](CLAUDE.md) | Sablon a projekted gyökerébe, a szögletes zárójeles részeket írd át / Template for the root of your project, fill in the brackets |
| [agisostack.md](agisostack.md) | AgIsoStack++ tudnivalók és buktatók / AgIsoStack++ notes and pitfalls |
| [testing.md](testing.md) | Tesztelés hardver nélkül / Testing without hardware |
| [DEMO_HU.md](DEMO_HU.md) | Saját demó munkagép közzététele lépésről lépésre |
| [DEMO_EN.md](DEMO_EN.md) | Publishing your own demo implement, step by step |
| [PROMPT.md](../proba_csomag/PROMPT.md) | Prompt a virtuális munkagéphez / Prompt for the virtual implement (Hungarian) |

**Használat:** másold a `CLAUDE.md`-t a projekted gyökerébe, az `agisostack.md`-t és a `testing.md`-t a `docs` mappájába. A Claude Code a `CLAUDE.md`-t minden induláskor elolvassa, a másik kettőt akkor, amikor kell.

**Use:** copy `CLAUDE.md` to the root of your project, and `agisostack.md` and `testing.md` to its `docs` folder. Claude Code reads `CLAUDE.md` at every start, and the other two when they are needed.

**Új munkagép / New implement:** [AgIsoImplementBase](https://github.com/gunicsba/AgIsoImplementBase), a `template` mappája a kiindulás / start from its `template` folder.

## Valódi példák / Real examples

- [Permetező / Sprayer](https://github.com/davidbalogh92/Isobus_Esp_Sprayer/blob/HEAD/CLAUDE.md) (Balogh Dávid, magyar)
- [Vetőgép / Seeder](https://github.com/davidbalogh92/Isobus_ESP_seeder_V2/blob/HEAD/CLAUDE.md) (Balogh Dávid, magyar)
- [AgOpenGPS](https://github.com/AgOpenGPS-Official/AgOpenGPS/blob/HEAD/CLAUDE.md)
- [AiO v4.5 panelek / boards](https://github.com/renatorgr/Boards/blob/HEAD/CLAUDE.md) (Renato)
