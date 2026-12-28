# Virtuális munkagép egy ISOBUS projekthez – prompt a Claude Code-hoz

Ezzel a prompttal készült a [permetező](https://github.com/davidbalogh92/Isobus_Esp_Sprayer/pull/3) és a [vetőgép](https://github.com/davidbalogh92/Isobus_ESP_seeder_V2/pull/3) virtuális változata, utólag megtisztítva és azzal kiegészítve, amit menet közben tanultunk. AgIsoStack++-ra épülő vezérlőhöz való. Másold be a projekted mappájában, és a szögletes zárójeles részeket írd át.

---

Készíts a(z) [projekt neve] vezérlőből virtuális munkagépet: PC-s programot, ami hardver nélkül csatlakozik egy valódi terminálhoz (AgIsoVirtualTerminal), és ugyanazt a vezérlő- és ISOBUS-kódot futtatja, mint a panel.

Először olvasd el az érintett fájlokat és a projekt szabályait, írj rövid tervet, és csak a jóváhagyásom után kezdd el. Külön ágon dolgozz. Push, PR és release csak akkor, ha kérem.

**Felépítés**
- A vezérlő magja és az ISOBUS réteg változtatás nélkül forduljon PC-re. Ha panelfüggő kód van bennük, azt előbb mutasd meg.
- A buszt a Proemion CANlink meghajtóval, TCP-n érje el: `--interface 127.0.0.1:30004`. A közös busz a [can-tcp-hub](https://github.com/gunicsba/can-tcp-hub).
- Az érzékelőket szimuláld a vezérlő kimenetéből. A sebesség az ISOBUS-ról jöjjön, `--speed` kapcsolóval legyen megadható traktor nélkül is.
- Az object pool legyen az exében. Egyetlen exe legyen, statikus futtatókönyvtárral, MSVC-n `/utf-8`-cal.
- Ha a projekt AgIsoStack++ verziója régebbi a CANlink meghajtónál, a verziót ne emeld: csak a meghajtó két fájlját töltsd le, rögzített commitból, ellenőrzőösszeggel.

**Teszt hardver nélkül**
- Egy automatikus teszt játsszon el egy CANlinket és egy terminált, és nézze meg a címfoglalást, a választ a címlekérdezésre és a VT kapcsolat indulását.
- A CI fordítsa és futtassa Windowson és Linuxon.
- A projekt meglévő tesztjeit is futtasd le. Ha valamelyik hibázik, nézd meg, hogy a módosítatlan kódon is hibázik-e.

**Próba valódi terminálon**
- Indítsd el a hubot, a terminált, a [virtuális traktort](https://github.com/gunicsba/AgIsoStripTill) és a munkagépet.
- Számold ki előre, mit kell látni, és azt hasonlítsd a mért értékhez. Permetezőnél például l/perc = l/ha × km/h × m / 600.
- Próbáld több sebességnél, a szakaszok zárásával, álló traktorral és kikapcsolt főkapcsolóval is.
- Ha valami nem úgy viselkedik, előbb a dokumentációban nézd meg, hogy nem beállítás-e.

**Licenc**
- Nézd meg a projekt licencét. Ha nincs, ne adj tovább belőle binárist, kérdezd meg a szerzőt.
- Az exe mellé kerüljön oda a licenc szövege, a szerző neve, és hogy pontosan melyik commitból készült.

A végén írd le röviden, mi változott, mit próbáltál ki ténylegesen, és mit nem.

---

## A próbacsomag összerakása

A [`csomag.json`](csomag.json) sorolja fel a munkagépeket: melyik repó, melyik commit, melyik program. A `python csomagol.py` mindegyiket lefordítja a saját repójából, letölti a hub legfrissebb kiadását, és elkészíti a magyar és az angol ZIP-et.

- **Új verzió:** írd át a commitot a `csomag.json`-ban.
- **Új munkagép:** új bejegyzés a `csomag.json`-ban, egy-egy bat fájl a [`files/hu`](files/hu) és a [`files/en`](files/en) mappában, és egy sor az `OLVASS_EL.txt`-ben meg a `README.txt`-ben.
- **Feltöltés után:** írd át a dátumot és a verziókat a két weboldal letöltés részében (`otthoni_proba_hu.html`, `try_at_home.html`).
