# Saját demó munkagép közzététele, lépésről lépésre

Annak szól, akinek van (vagy készül) egy AgIsoStack++-ra épülő ISOBUS vezérlője, és szeretné, hogy mások panel nélkül, a saját gépükön kipróbálhassák. A végén egy exe lesz, ami a [próbacsomag](https://gunicsba.github.io/ISOBUS/otthoni_proba_hu.html) termináljához és traktorjához csatlakozik.

**Amire szükség van:** Windowsos gép, Git, CMake, Visual Studio C++-szal, Python és egy GitHub-fiók. A lépések nagy részét a Claude Code el tudja végezni.

## 1. Próbáld ki a kész csomagot
Töltsd le a próbacsomagot, és indíts el benne egy munkagépet. Így látod, mi a cél, és hogy a géped, a hub és a terminál jól működik.

## 2. Tisztázd, mit adhatsz közre
- Legyen `LICENSE` fájl a repóban. Licenc nélkül más nem adhatja tovább a programodat.
- Ha más kódjából indultál ki, nézd meg annak a licencét. Ha nincs neki, kérdezd meg a szerzőt.
- GPL-es kódnál az exe mellé a pontos forráskódot is elérhetővé kell tenni.
- Ne legyen a repóban jelszó, ügyféladat, vagy az ISO szabványból másolt szöveg. A régi commitokat is nézd meg.

## 3. Válaszd külön a vezérlést a paneltől
A szabályzás ne hívjon közvetlenül lábat, relét vagy szenzort. A panel csak bemeneteket ad és kimeneteket kap. Így ugyanaz a kód fut a PC-n és a panelen, és a demó tényleg a te vezérlődet mutatja.

## 4. Készítsd el a PC-s programot
Másold a projektedbe a [CLAUDE.md sablont](CLAUDE.md), az [agisostack.md](agisostack.md)-t és a [testing.md](testing.md)-t, aztán add oda a Claude-nak a [kész promptot](../proba_csomag/PROMPT.md). A programnak ezt kell tudnia:
- `--interface 127.0.0.1:30004`: ezen a címen éri el a buszt
- `--speed 8`: sebesség traktor nélkül
- szimulált érzékelők, amelyek a vezérlő kimenetét követik
- egyetlen exe, külön telepítendő fájlok nélkül

## 5. Adj neki saját azonosítót
Az ISOBUS NAME legyen egyedi, különben ütközik egy másik munkagéppel. Más cég gyártókódját ne használd. A portot nem kell egyeztetni: a hub minden portja ugyanaz a busz, és egy porton több program is lehet.

## 6. Teszteld
A [testing.md](testing.md) sorrendjében: vezérlés, képernyők, automatikus buszteszt, végül valódi terminál. Számold ki előre, mit kell látnod, és azt hasonlítsd össze a mért értékkel. Próbáld ki egy másik munkagéppel együtt is, és egy olyan gépen, ahol nincs fejlesztőkörnyezet.

## 7. Írd le őszintén, mit tud
A README-be kerüljön bele:
- egy mondat arról, milyen gép, és egy valódi képernyőkép
- az indítás menete és a képernyők nyelve
- mi szimulált benne
- mit próbáltál ki, és mit nem: PC-n, asztalon, valódi gépen
- hogy nem tanúsított termék, és garancia nélkül adod

## 8. Tedd ki
1. Futtasd a fordítást és a teszteket GitHub Actionsben is.
2. Készíts GitHub kiadást: exe, licenc, és hogy melyik commitból készült.
3. Töltsd le te is a kiadást, és azt indítsd el, ne a saját gépeden fordítottat.
4. Az aláíratlan exére a Windows figyelmeztethet. Ezt írd bele a leírásba.

## 9. Mutasd meg
- Írd be a [„ki mire használja az AgIsoStack++-t” témába](https://github.com/Open-Agriculture/AgIsoStack-plus-plus/discussions/1035): mi ez, egy kép, egy link. Angolul érdemes.
- Ha a próbacsomagba is szeretnéd, nyiss egy pull requestet a [gunicsba.github.io](https://github.com/gunicsba/gunicsba.github.io) repóban. Kell hozzá egy bejegyzés a [`csomag.json`](../proba_csomag/csomag.json)-ban (repó, commit, program, licenc), egy-egy bat fájl a [`files/hu` és `files/en`](../proba_csomag/files) mappában, és egy-egy sor az `OLVASS_EL.txt`-ben meg a `README.txt`-ben.

## Ellenőrzőlista
- [ ] van licenc, és a felhasznált kódoké is rendben van
- [ ] nincs a repóban jelszó, ügyféladat, szabványszöveg
- [ ] egyedi NAME
- [ ] a tesztek a CI-ben is átmennek
- [ ] valódi terminálon, több sebességnél kipróbálva
- [ ] fejlesztőkörnyezet nélküli gépen is elindul
- [ ] a leírásban benne van, mi szimulált és mi nincs kipróbálva
- [ ] a kiadásból kiderül, melyik commitból készült
