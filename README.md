# TestovanieBot

Súkromný, nekomerčný hobby Discord bot o bratislavskej MHD. Výstupy chodia len do súkromného Discordu majiteľa.
*Private, non-commercial hobby bot about Bratislava public transport; output goes only to the owner's private Discord.*

## Čo robí s imhd.sk / What it does with imhd.sk

**SK:** Sťahovanie z imhd.sk je **vypnuté** (`IMHD_ENABLED=0`). Jedinou výnimkou je sledovanie **jedinej stránky
<https://imhd.sk/ba/vyprava>**, **najviac 24 požiadaviek za deň** (raz za hodinu, jeden pokus bez opakovania).
Bot z nej iba zistí, či je niektorý obľúbený voz zo zoznamu `watch_evc.txt` práve vonku, a pošle o tom správu do
súkromného Discordu. Nič iné z imhd.sk nesťahuje (ani stránky vozidiel, ani NAD, ani obrázky) a obsah nearchivuje.
Zapína to samostatný príznak `VYPRAVA_ENABLED` vo workflowe [`vyprava.yml`](.github/workflows/vyprava.yml).

**EN:** Downloading from imhd.sk is **disabled** (`IMHD_ENABLED=0`). The only exception is a **single page,
<https://imhd.sk/ba/vyprava>, at most 24 requests per day** (hourly, one attempt, no retries). The bot only checks
whether one of a few favourite vehicles (`watch_evc.txt`) is out today and posts that to a private Discord.
Nothing else is fetched from imhd.sk and no content is archived.

**Námietky / Objections:** ak máte akýkoľvek nesúhlas s prevádzkou tohto nekomerčného hobby bota, napíšte na
**qrmahba@gmail.com** a vypne sa aj toto (workflow sa okamžite zastaví). If you object to this hobby bot running,
write to **qrmahba@gmail.com** and it will be switched off immediately.

Bot sa v hlavičke `User-Agent` identifikuje a uvádza odkaz na tento repozitár aj kontakt.
Viac v [KONTAKT+UPOZORNENIE.md](KONTAKT+UPOZORNENIE.md).

## Ďalšie funkcie / Other features
Sledovanie súborov DPB (blob monitor), vianočná výprava z dpb.sk, ručné záznamy a správy cez workflow `watch`
(polia `manual_*`), polohy vozidiel z otvorených dát mesta.
