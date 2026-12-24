# TestovanieBot

Súkromný, nekomerčný hobby Discord bot o bratislavskej MHD. Výstupy chodia len do súkromného Discordu majiteľa.
*Private, non-commercial hobby bot about Bratislava public transport; output goes only to the owner's private Discord.*

## ⛔ Čítanie z imhd.sk aj z DPB je MOMENTÁLNE VYPNUTÉ / Reading from imhd.sk AND DPB is CURRENTLY DISABLED ⛔

**SK:** Bot teraz **nerobí žiadne požiadavky na imhd.sk ani na stránky DPB**. Vypnuté je všetko:
- imhd.sk: kontrola vozidiel, špeciálne vozy, NAD, zhrnutie dňa z dát imhd, aj sledovanie stránky `/ba/vyprava`
  (`IMHD_ENABLED=0`, `VYPRAVA_ENABLED=0`),
- DPB: čítanie vianočnej výpravy z dpb.sk/vianoce (`XMAS_DPB_ENABLED=0`) aj sledovanie súborov DPB, tzv. blob
  monitor (`BLOB_ENABLED=0`).

Najprv chcem získať oficiálne povolenie od prevádzkovateľov. Fungujú len **ručné funkcie** cez workflow `watch`
(polia `manual_*` a `xmas_manual`): ručné vypravenie, NAD, náhradný voz, zhrnutie dňa z ručných záznamov a
vianočná výprava zo ručne zadaných dní. Z internetu sa pri nich sťahujú len obrázky liniek z Wikimedia Commons.

**EN:** The bot currently makes **no requests to imhd.sk or to DPB websites**. Everything is disabled: imhd.sk
(vehicle checks, special vehicles, NAD, daily summary from imhd data and the `/ba/vyprava` page) and DPB (the
Christmas timetable from dpb.sk/vianoce and the DPB file monitor). Only **manual features** run through the `watch`
workflow (`manual_*` and `xmas_manual` fields); they fetch nothing but line images from Wikimedia Commons.

Zapnutie po získaní povolenia / To re-enable after permission: `IMHD_ENABLED=1`, `VYPRAVA_ENABLED=1`,
`XMAS_DPB_ENABLED=1`, `BLOB_ENABLED=1` (pozri / see [`watch.yml`](.github/workflows/watch.yml),
[`vyprava.yml`](.github/workflows/vyprava.yml)).

**Námietky / Objections:** ak máte akýkoľvek nesúhlas s prevádzkou tohto nekomerčného hobby bota, napíšte na
**qrmahba@gmail.com** a bot ostane vypnutý aj po získaní povolenia (workflow sa okamžite zastaví). If you object to this hobby bot running,
write to **qrmahba@gmail.com** and it will stay switched off.

Bot sa v hlavičke `User-Agent` identifikuje a uvádza odkaz na tento repozitár aj kontakt.
Viac v [KONTAKT+UPOZORNENIE.md](KONTAKT+UPOZORNENIE.md).

## Ďalšie funkcie / Other features
Ručné záznamy a správy cez workflow `watch` (polia `manual_*`, `xmas_manual`): vypravenie, NAD, náhradný voz,
zhrnutie dňa a vianočná výprava z ručne zadaných dní. Sledovanie súborov DPB (blob monitor), vianočná výprava
z dpb.sk a polohy vozidiel sú momentálne vypnuté alebo nedostupné.
