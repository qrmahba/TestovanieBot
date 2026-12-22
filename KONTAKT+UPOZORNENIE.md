# ⛔ SŤAHOVANIE Z imhd.sk JE MOMENTÁLNE VYPNUTÉ ⛔
# ⛔ DOWNLOADING FROM imhd.sk IS CURRENTLY DISABLED ⛔

**SK:** BOT MOMENTÁLNE NEROBÍ ŽIADNE POŽIADAVKY NA imhd.sk. Najprv chcem získať oficiálne povolenie od prevádzkovateľa. Funkcie závislé od imhd.sk (kontrola vozidiel, špeciálne vozy, NAD, zhrnutie dňa, obrázky) sú vypnuté, okrem hodinovej kontroly jedinej stránky /ba/vyprava (pozri nižšie). Sledovanie súborov DPB (blob monitor) a vianočná výprava z dpb.sk fungujú ďalej.

**EN:** EXCEPT FOR ONE PAGE (see below), THE BOT CURRENTLY MAKES NO REQUESTS TO imhd.sk. I want to obtain official permission from the operator first. All imhd.sk-dependent features (vehicle checks, special vehicles, NAD, daily summary, images) are disabled. The DPB file monitor (blob monitor) and the Christmas dispatch from dpb.sk keep working.

Zapnutie po získaní povolenia / To re-enable after permission is granted: `IMHD_ENABLED=1`.

**JEDINÁ VÝNIMKA / ONLY EXCEPTION:** SK: sleduje sa len stránka `https://imhd.sk/ba/vyprava`, **najviac 24 požiadaviek za deň** (raz za hodinu), nič iné z imhd.sk. Bot iba pošle do súkromného Discordu, či je obľúbený voz vonku. Pri akomkoľvek nesúhlase s prevádzkou nekomerčného hobby bota píšte na **qrmahba@gmail.com** a vypne sa aj toto. EN: only the page `https://imhd.sk/ba/vyprava` is read, **at most 24 requests per day** (hourly), nothing else from imhd.sk; the bot just reports to a private Discord whether a favourite vehicle is out. Objections: **qrmahba@gmail.com**, it will be switched off immediately.

---

# Upozornenie / Notice

```
```text
╔══════════════════════════════════════════════════════════════════════════════╗
  UPOZORNENIE PRE PREVÁDZKOVATEĽOV imhd.sk A DPB
  NOTICE FOR imhd.sk AND DPB OPERATORS
╚══════════════════════════════════════════════════════════════════════════════╝

SK:
Tento projekt je súkromný, nekomerčný hobby projekt vytvorený zo záujmu
o bratislavskú mestskú hromadnú dopravu. Je určený výhradne na osobné
sledovanie verejne dostupných informácií o vozidlách a prevádzke DPB.

- Všetky výstupy bota (textové správy, informácie a obrázky) sa odosielajú
  výhradne do súkromných Discord kanálov, ku ktorým má prístup iba majiteľ
  bota. Obsah nie je verejne publikovaný, ďalej distribuovaný ani predávaný.

- Bot používa lokálnu SQLite databázu na uchovávanie aktuálneho stavu
  sledovaných a postupne kontrolovaných vozidiel, záznamov o vypravení
  a technických údajov potrebných na porovnávanie zmien medzi kontrolami.
  Neslúži na vytváranie ani prevádzkovanie verejnej databázy iMHD obsahu.

- Zameriava sa predovšetkým na vybrané vozidlá (napr. historické a špeciálne),
  ich evidenčné údaje a záznamy o vypravení. Okrem toho vykonáva aj postupnú
  kontrolu dostupných stránok vozidiel a sleduje vybrané informácie
  a súbory zverejnené DPB.

- Kontroly sú časovo obmedzené a rozložené do intervalov. Bot používa
  prestávky medzi požiadavkami, obmedzený počet súbežných požiadaviek
  a pri HTTP chybách 429 alebo 5xx automaticky čaká pred ďalším pokusom.
  Frekvencia kontrol je konfigurovateľná.

- Bot sa pri HTTP požiadavkách identifikuje prostredníctvom hlavičky
  User-Agent a uvádza odkaz na svoj zdrojový repozitár.

- Všetky autorské práva k pôvodnému obsahu, fotografiám, výkresom,
  textom a ďalším materiálom zostávajú ich príslušným vlastníkom
  a autorom. Tento projekt si na ne nenárokuje žiadne vlastnícke práva.

- Projekt nie je oficiálne spojený s iMHD.sk ani Dopravným podnikom
  Bratislava. Jeho existencia ani spôsob fungovania nepredstavujú
  tvrdenie o súhlase alebo schválení zo strany týchto subjektov.

V prípade akýchkoľvek otázok, námietok alebo požiadaviek na obmedzenie
frekvencie kontrol, vypnutie získavania obrázkov či úplné zastavenie
bota ma, prosím, kontaktujte na qrmahba@gmail.com.

Som pripravený projekt upraviť alebo jeho činnosť bezodkladne zastaviť.


EN:
This is a private, non-commercial hobby project created out of personal
interest in Bratislava's public transport system. Its sole purpose is
to monitor publicly available information about DPB vehicles and operations
for personal use.

- All bot output (messages, information and images) is sent exclusively
  to private Discord channels accessible only to the bot owner.
  Nothing is publicly published, redistributed or sold.

- The bot uses a local SQLite database to retain the current state of
  monitored and periodically checked vehicles, dispatch records and
  technical information required to compare changes between checks.
  It is not intended to create or operate a public database of iMHD content.

- Its primary focus is on selected vehicles (including historic and
  special vehicles), their identification details and dispatch records.
  It also performs periodic checks of vehicle pages and monitors selected
  information and files published by DPB.

- Checks are scheduled and distributed over time. The bot uses delays
  between requests, a limited number of concurrent requests and automatic
  waiting periods when HTTP 429 or 5xx errors occur. Monitoring frequency
  is configurable.

- The bot identifies itself through its HTTP User-Agent header and
  provides a link to its source-code repository.

- All rights to original content, photographs, technical drawings, texts
  and other materials remain with their respective owners and authors.
  This project does not claim ownership of any such material.

- This is an independent project and is not officially affiliated with
  or endorsed by imhd.sk or Dopravný podnik Bratislava.

If you have any questions, objections or requests to reduce the monitoring
frequency, disable image retrieval or completely stop the bot, please
contact me at qrmahba@gmail.com.

I am willing to modify the project or discontinue its operation without delay.
```
