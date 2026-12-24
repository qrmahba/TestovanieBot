#!/usr/bin/env python3
"""
████████████████████████████████████████████████████████████████████████████████
  !!! SŤAHOVANIE Z imhd.sk JE MOMENTÁLNE VYPNUTÉ !!!
  !!! DOWNLOADING FROM imhd.sk IS CURRENTLY DISABLED !!!
  Dôvod: najprv chcem získať oficiálne povolenie od prevádzkovateľa imhd.sk.
  Reason: I want to obtain official permission from the imhd.sk operator first.
  Bot teraz nerobí ŽIADNE požiadavky na imhd.sk (ani vozidlá, ani NAD, ani obrázky).
  Zapnutie po získaní povolenia: nastav env IMHD_ENABLED=1 (pozri .github/workflows/watch.yml).

  (MOMENTÁLNE VYPNUTÉ: VYPRAVA_ENABLED=0, nesťahuje sa NIČ.) Pôvodná jediná výnimka (samostatný príznak VYPRAVA_ENABLED, workflow vyprava.yml): sleduje sa LEN stránka
  https://imhd.sk/ba/vyprava, NAJVIAC 24 POŽIADAVIEK ZA DEŇ (raz za hodinu), jeden pokus bez opakovania.
  Bot len pošle do súkromného Discordu, či je obľúbený voz vonku. Pri akomkoľvek nesúhlase s prevádzkou
  tohto nekomerčného hobby bota píšte na qrmahba@gmail.com a vypne sa aj toto.
  ONLY EXCEPTION: just the page https://imhd.sk/ba/vyprava is read, at most 24 requests per day (hourly).
  Objections: qrmahba@gmail.com - it will be switched off immediately.
████████████████████████████████████████████████████████████████████████████████

╔══════════════════════════════════════════════════════════════════════════════╗
  UPOZORNENIE PRE PREVÁDZKOVATEĽOV imhd.sk A DPB  /  NOTICE FOR imhd.sk AND DPB STAFF
╚══════════════════════════════════════════════════════════════════════════════╝
SK: Tento nástroj je súkromný, nekomerčný a vznikol čisto zo záujmu o bratislavskú MHD.
    - Výstupy (správy, obrázky) sa posielajú iba do SÚKROMNÉHO Discord kanála, ktorý vidí
      jediná osoba: majiteľ bota. Nič sa nezverejňuje, nešíri ani nepredáva.
    - Bot nič nearchivuje: obrázky a údaje sa len krátko spracujú v pamäti a zobrazia v tomto
      súkromnom kanáli; neprevádzkuje sa žiadna verejná kópia ani databáza obsahu imhd.sk.
    - Zaujímajú ho iba vybrané vozidlá (napr. historické a špeciálne) a ich záznamy o vypravení,
      teda to, čo je na imhd.sk verejne dostupné každému návštevníkovi.
    - Záťaž je zámerne nízka: pauzy medzi požiadavkami, bez paralelného sťahovania na GitHub
      Actions, špeciálne vozy sa kontrolujú len raz denne, pri chybe 429/5xx sa robí pauza.
    - Bot sa v hlavičke User-Agent otvorene identifikuje a odkazuje na tento repozitár.
    - Autorstvo obsahu (texty, fotografie, výkresy, údaje) ostáva na imhd.sk a ich autoroch.
      Cieľom nie je porušovať ich práva; podľa mienky prevádzkovateľa takéto osobné súkromné
      použitie do nich nezasahuje. Ak máte iný názor alebo požiadavku (obmedziť frekvenciu,
      vypnúť sťahovanie obrázkov, úplne zastaviť), ozvite sa cez kontakt v repozitári a bot
      sa upraví alebo vypne bez zdržania.
EN: Private, non-commercial hobby tool. Output goes only to a private Discord channel that
    only the bot owner can see; nothing is published, redistributed or sold, and no copy or
    archive of imhd.sk content is kept. It only looks at a few selected vehicles' publicly
    visible pages, at a deliberately low request rate, and identifies itself in the User-Agent.
    All content remains the property of imhd.sk and its authors. If you object or want it
    throttled/stopped, contact the repository owner and it will be changed or shut down.

Discord bot, ktorý sleduje:
  1) dpba.blob.core.windows.net  - nové / zmenené súbory (cestovné poriadky a pod.)
  2) imhd.sk/ba/vozidlo/<id>      - zmeny vybraných kolóniek a výpravu sledovaných vozidiel

Admin pridáva sledované evidenčné čísla do súboru watch_evc.txt (pre ne sa hlásia aj nové vypravenia).

Spustenie:      python bot.py
Test parsera:   python bot.py --test-id 10094
Test NAD:       python bot.py --test-nad X1      (výprava liniek X1/X3/X4/X9 sa kontroluje pri každom prechode)
Test blobov:    python bot.py --test-blob
Speci vozy:     speci.txt (Typ - EVČ - ID); test: python bot.py --test-speci 217, ostrý test: --once --speci-test
Ručné vypravenie (BEZ imhd.sk, funguje aj keď je imhd vypnuté): na Discord pošle ručne zadané vypravenie
                v rovnakom vzhľade ako z imhd (aj s vianočným podkladom podľa EVČ), nič neukladá:
                python bot.py --manual --date 6.12.2026 --run 91/1 --evc 215 --typ T2
                (pridaj --preview vysledok.png, ak chceš len obrázok do súboru bez Discordu; v GitHub Actions
                 stačí Run workflow a vyplniť polia manual_*). Každé odoslané ručné vypravenie sa zapíše do
                 manual_runs.json a kým je imhd.sk vypnuté, ZHRNUTIE DŇA (21:40 aj --summary) sa skladá z nich.
                NÁHRADNÝ VOZ (TRVALÁ funkcia, ostane aj po zapnutí imhd): python bot.py --manual --sub 2 --evc 4927
                --typ "Mercedes-Benz O 530" --time 4:00-5:00 (trojuholník + poradie, pod ním typ a EVČ, čas hradenia)
                Ručná NAD (úsek určí bot podľa poradia): python bot.py --manual --nad "X3: 21 4274 SOR NB 18 + 22 4301"
                Výpis záznamov dňa:  python bot.py --manual --list [--date 6.12.2026]
                Zmazanie (podľa čísel z výpisu): python bot.py --manual --remove 2   (aj 1,3 alebo 2-4 alebo all)
"""
import argparse
import asyncio
import hashlib
import html as htmllib
import io
import json
import logging
import math
import os
import re
import sqlite3
import time
import random
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from urllib.parse import quote, unquote, urljoin
from zoneinfo import ZoneInfo

import aiohttp
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger("bot")


def env_int(name, default):
    return int(os.getenv(name) or default)


def env_float(name, default):
    return float(os.getenv(name) or default)


# ----------------------------------------------------------------------------- config
TOKEN = os.getenv("DISCORD_TOKEN", "")
CHANNEL_ID = env_int("CHANNEL_ID", 0)                    # default kanál pre všetko
IMHD_CHANNEL_ID = env_int("IMHD_CHANNEL_ID", CHANNEL_ID)
BLOB_CHANNEL_ID = env_int("BLOB_CHANNEL_ID", CHANNEL_ID)

WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "")       # ak je nastavené, bot token netreba
DB_PATH = os.getenv("DB_PATH", "state.db")
USER_AGENT = os.getenv("USER_AGENT", "dpb-imhd-watcher/1.0 (private non-commercial hobby tool; https://github.com/qrmahba/TestovanieBot; contact: qrmahba@gmail.com)")
LINE_IMG_URL = "https://commons.wikimedia.org/wiki/Special:FilePath/Linka_{line}_(Bratislava).svg?width=500"
# linky, ktorých súbor na Commons má iný názov (letné verzie): Linka_A_Leto_(Bratislava).svg
LINE_IMG_NAMES = {"A": "A_Leto", "H": "H_Leto", "M": "M_Leto"}

# imhd.sk
# !!! HLAVNÝ VYPÍNAČ: SŤAHOVANIE Z imhd.sk JE MOMENTÁLNE VYPNUTÉ (kým nezískam oficiálne povolenie) !!!
# Zapnutie len cez env IMHD_ENABLED=1 (1/true/yes/on). Bez neho sa na imhd.sk nepošle ani jeden request.
IMHD_ENABLED = os.getenv("IMHD_ENABLED", "0").strip().lower() in ("1", "true", "yes", "on")
IMHD_URL =os.getenv("IMHD_URL", "https://imhd.sk/ba/vozidlo/{id}/x")
IMHD_MIN_ID = env_int("IMHD_MIN_ID", 1)
IMHD_MAX_ID = env_int("IMHD_MAX_ID", 15000)
IMHD_CONCURRENCY = env_int("IMHD_CONCURRENCY", 3)        # paralelné requesty
IMHD_DELAY = env_float("IMHD_DELAY", 0.4)                # pauza (s) po každom requeste na workera
IMHD_CYCLE_MIN = env_float("IMHD_CYCLE_MIN", 60)         # min. odstup medzi štartmi cyklov (min)
IMHD_MAX_MINUTES = env_float("IMHD_MAX_MINUTES", 0)      # poistka: max dĺžka jedného prechodu (0 = bez limitu)
IMHD_FULL_CYCLE_H = env_float("IMHD_FULL_CYCLE_H", 24)    # každé existujúce vozidlo sa skontroluje raz za X hodín
IMHD_MISSING_CYCLE_H = env_float("IMHD_MISSING_CYCLE_H", 168)  # prázdne ID raz za X hodín
IMHD_MAX_ERRORS = env_int("IMHD_MAX_ERRORS", 10)          # po toľkých chybách za sebou sa prechod zastaví

# imhd.sk/ba/vyprava - JEDINÁ povolená výnimka z vypnutého imhd.sk (samostatný príznak, nezapína nič iné)
# Číta sa VÝHRADNE stránka https://imhd.sk/ba/vyprava (adresa je napevno v kóde, nedá sa zmeniť cez env), najviac
# 24 požiadaviek za deň (raz za hodinu), jeden pokus bez opakovania. Hlási len, či je sledovaný voz (watch_evc.txt) vonku.
VYPRAVA_ENABLED = os.getenv("VYPRAVA_ENABLED", "0").strip().lower() in ("1", "true", "yes", "on")
VYPRAVA_URL = "https://imhd.sk/ba/vyprava"
VYPRAVA_MAX_PER_DAY = min(24, env_int("VYPRAVA_MAX_PER_DAY", 24))   # env môže limit len znížiť
VYPRAVA_MIN_GAP_MIN = 55                                            # min. odstup dvoch požiadaviek (min); budík ide po 15 min -> raz za hodinu
VYPRAVA_STATE = os.getenv("VYPRAVA_STATE", "vyprava_state.json")
VYPRAVA_FORCE = os.getenv("VYPRAVA_FORCE", "0").strip().lower() in ("1", "true", "yes", "on")   # ručne: preskočí len odstup, nie denný limit

# Azure blob
BLOB_BASE = os.getenv("BLOB_BASE", "https://dpba.blob.core.windows.net/media")
BLOB_PREFIX = os.getenv("BLOB_PREFIX", "Default/Dokumenty/")
BLOB_PAGES = [p.strip() for p in os.getenv("BLOB_PAGES", "https://www.dpb.sk/").split(",") if p.strip()]
BLOB_WATCH_FILE = os.getenv("BLOB_WATCH_FILE", "blob_watch.txt")
BLOB_INTERVAL_MIN = env_float("BLOB_INTERVAL_MIN", 30)
# Blob monitor (sledovanie súborov DPB na dpba.blob.core.windows.net a odkazov na www.dpb.sk) je VYPNUTÝ. Zapnutie: BLOB_ENABLED=1.
BLOB_ENABLED = os.getenv("BLOB_ENABLED", "0").strip().lower() in ("1", "true", "yes", "on")
IMHD_INTERVAL_H = env_float("IMHD_INTERVAL_H", 2)        # interval od prvého spustenia (--once --scheduled)
EVC_WATCH_FILE = os.getenv("EVC_WATCH_FILE", "watch_evc.txt")
TIMEZONE = os.getenv("TIMEZONE", "Europe/Bratislava")    # podľa tohto času sa určuje "dnešný" deň

# NAD (náhradná autobusová doprava): výprava liniek X1/X3/X4/X9 sa kontroluje pri každom prechode (2 h)
NAD_URL = os.getenv("NAD_URL", "https://imhd.sk/ba/vyprava-vyhladavanie?linka={line}")
NAD_LINES = tuple(x.strip().upper() for x in
                  os.getenv("NAD_LINES", "X1,X3,X4,X9,X32,X42,X47,X49,X72").split(",") if x.strip())
# linky s náhodným poradím: pri akomkoľvek poradí sa namiesto úseku vypíše táto hláška
NAD_NOTES = {
    "X32": "Kramáre sú znova cooked 🥀",
    "X42": "Kramáre sú znova cooked 🥀",
    "X49": "Kramáre sú znova cooked 🥀",
    "X47": "Hrad je cooked 🥀",
    "X72": "Vrakuňa je cooked 🥀",
}
# obrázky liniek priamo v repozitári (line_images/X32.png ...); majú prednosť pred Commons
LOCAL_IMG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "line_images")
LOCAL_IMG_NAMES = {"❄": "snowflake", "⚠": "NAHRADNY-VOZ", "⚠️": "NAHRADNY-VOZ"}                     # linka ❄ (vločka) -> line_images/snowflake.png
# grafické karty výpravy: podklad (farba RGB alebo súbor v styles/), textúra navrch a miesto pre obrázok linky
STYLE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "styles")
_BUS_BOX = (25, 85, 507, 506)         # x, y, šírka, výška
_TRAM_BOX = (23, 80, 512, 512)
CARD_STYLES = {                       # EVČ (ako vo watch_evc.txt) -> vzhľad; ostatné majú jednoduchý obrázok
    "4927": {"background": (27, 93, 75), "texture": "textura_bus.png", "box": _BUS_BOX},
    "6833": {"background": "podklad_trolejbus.png", "texture": "textura_bus.png", "box": _BUS_BOX},
    "215": {"background": (3, 58, 102), "texture": "textura_elektricka.png", "box": _TRAM_BOX},
    "7402": {"background": (3, 58, 102), "texture": "textura_elektricka.png", "box": _TRAM_BOX},
}
CARD_SIZE = (1000, 683)
FONT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "RobotoCondensed-Medium.ttf")
SUMMARY_FROM = os.getenv("SUMMARY_FROM", "21:40")   # zhrnutie dňa: pri prvom prebudení po tomto čase
EVC_IMAGES = {"215": "cislo_215.png"}               # EVČ, ktoré sa v zhrnutí kreslí ako obrázok
BADGE_HEIGHT = 120                    # výška obrázka linky v jednoduchom obrázku
# úsek podľa poradia: (od, do, názov)
NAD_SECTIONS = {
    "X1": [(1, 9, "Blumentál - Hlavná stanica")],
    "X3": [(1, 9, "Depo Krasňany - Tbiliská"), (11, 19, "Farského - Centrum"),
           (21, 29, "Blumentál - Depo Krasňany"), (31, 39, "Depo Jurajov dvor - Stn. Nové Mesto"),
           (41, 51, "Južné mesto - Centrum"), (61, 74, "Južné mesto - Farského"),
           (81, 93, "Blumentál - Tbiliská")],
    "X4": [(1, 13, "Pri kríži - Chatam Sófer"), (21, 29, "Depo Jurajov dvor - Zlaté piesky"),
           (31, 39, "Depo Jurajov dvor - Stn. Nové Mesto"), (41, 49, "Blumentál - Stn. Nové Mesto"),
           (61, 69, "Metrologický ústav - Chatam Sófer"), (81, 89, "Metrologický ústav - Pri kríži")],
    "X9": [(1, 9, "Blumentál - Astronomická"), (21, 29, "Trnavské mýto - Astronomická")],
}


# špeciálne vozy (speci.txt): riadok 'Typ - EVČ - ID' alebo 'Typ - EVČ - ID - odkaz na obrázok'
SPECI_FILE = os.getenv("SPECI_FILE", "speci.txt")
SPECI_FROM = os.getenv("SPECI_FROM", "15:40")             # špeciálne vozy: raz denne, pri prvom prebudení v tomto okne
SPECI_TO = os.getenv("SPECI_TO", "16:05")
SPECI_PING_ID = os.getenv("SPECI_PING_ID", "715528678804684821")   # kto sa pinguje, keď je špeciálny voz vonku
SPECI_ONLY = os.getenv("SPECI_ONLY", "")                  # test: len voz s týmto EVČ alebo ID (prázdne = všetky)
SPECI_SEEN_KEY = "speci_seen"

EVC_KEY = "Evidenčné číslo"
DISPATCH_KEY = "Posledné záznamy o vypravení"
# kolonky, ktorých zmena sa hlási pri všetkých vozidlách
TRACKED_FIELDS = ("Štátne evidenčné číslo vozidla (EČV/ŠPZ)", "Depo", "Reklamy",
                  "Rekonštrukcie a úpravy", "Doplňujúce informácie")
DATE_RE = re.compile(r"\b\d{1,2}\.\s?\d{1,2}\.\s?\d{4}\b")
# linka/poradie: 83/12, N34/1, A/2, H130-E/5, ❄/1 (linka = čokoľvek bez medzery a lomky)
RUN_RE = re.compile(r"(?<!\S)([^\s/]{1,12})/(\d{1,3})(?!\S)")
# vozidlo môže mať viac evidenčných čísel: "215 do 1975; 230II 1976 – 1983; 215 od 1995"
EVC_LABEL_RE = re.compile(r"^\s*Evidenčné čísl[oa]\s*:?")

BLOB_RE = re.compile(r"https?://dpba\.blob\.core\.windows\.net/[^\s\"'<>)\\]+", re.I)



# ----------------------------------------------------------------------------- db
def open_db(path=None):
    db = sqlite3.connect(path or DB_PATH)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS vehicles(
            id INTEGER PRIMARY KEY, state TEXT, missing INTEGER DEFAULT 0, checked REAL);
        CREATE TABLE IF NOT EXISTS blobs(
            url TEXT PRIMARY KEY, etag TEXT, lastmod TEXT, size TEXT, status INTEGER);
        CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
        """
    )
    db.commit()
    return db


def meta_get(db, k):
    r = db.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
    return r[0] if r else None


def meta_set(db, k, v):
    db.execute("INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))
    db.commit()


# ----------------------------------------------------------------------------- imhd parser
def clean(node):
    return " ".join(node.get_text(" ").split())


def cell_value(cell):
    """Text hodnoty; viac riadkov (napr. informačný systém) oddelí bodkočiarkou."""
    raw = str(cell)
    raw = re.sub(r"<br\s*/?>|</(li|div|p|tr)>", "\n", raw)
    text = BeautifulSoup(raw, "html.parser").get_text(" ")
    lines = [" ".join(x.split()) for x in text.split("\n")]
    out = "; ".join(x for x in lines if x)
    return re.sub(r" ([,;)])", r"\1", out)


def spec_rows(soup):
    """Nájde blok s 'Evidenčné číslo' a vráti [(názov kolonky, element s hodnotou)].
    Zvláda tabuľku, <dl> aj zoznam <li>Názov: hodnota</li>."""
    anchor = soup.find(string=EVC_LABEL_RE)
    if anchor is None:
        return []
    row = anchor.find_parent(["tr", "dt", "li"])
    if row is None:
        return []
    rows = []
    if row.name == "tr":
        table = row.find_parent("table")
        for tr in table.find_all("tr"):
            if tr.find_parent("table") is not table:
                continue  # vnorená tabuľka (vypravenia)
            cells = tr.find_all(["th", "td"], recursive=False)
            if len(cells) >= 2:
                rows.append((clean(cells[0]).rstrip(" :"), cells[1]))
    elif row.name == "dt":
        for dt in row.parent.find_all("dt"):
            dd = dt.find_next_sibling("dd")
            if dd is not None:
                rows.append((clean(dt).rstrip(" :"), dd))
    else:
        for li in row.parent.find_all("li", recursive=False):
            inner = li.decode_contents()
            if ":" not in clean(li):
                continue
            label = clean(li).split(":", 1)[0].strip()
            value = re.sub(r"^.*?:(?!//)", "", inner, count=1, flags=re.S)
            rows.append((label, BeautifulSoup(f"<div>{value}</div>", "html.parser")))
    # "Evidenčné čísla" (viac čísel) aj "Evidenčné číslo" ukladáme pod jeden kľúč
    return [(EVC_KEY if EVC_LABEL_RE.match(k) else k, v) for k, v in rows if k]


def norm_dispatch_text(text):
    """Zjednotí zápis linky: ❄️/❅/❆ -> ❄, bez variačných znakov, bez slova 'Linka', '9 /61' -> '9/61'."""
    text = text.replace("️", "").replace("​", "")
    text = re.sub("[❅❆]", "❄", text)
    text = re.sub(r"\bLinka\s+", "", text, flags=re.I)
    text = re.sub(r"\bNámrazovka\s*[-–]\s*T\b", "Námrazovka-T", text, flags=re.I)   # 'Námrazovka - T' -> jedno slovo
    text = re.sub(r"\b(H130)\s*[-–]\s*([AET])\b", r"\1-\2", text)
    return re.sub(r"\s*/\s*", "/", text)


def parse_dispatch(text):
    """'10.11.2026 83 /12 16.8.2026 N34 /1 4.12.2026 ❄ /1 9 /61' -> ['10.11.2026 83/12', ..., '4.12.2026 ❄/1', ...]"""
    text = norm_dispatch_text(text)
    dates = list(DATE_RE.finditer(text))
    out = []
    for i, d in enumerate(dates):
        end = dates[i + 1].start() if i + 1 < len(dates) else len(text)
        date = re.sub(r"\s", "", d.group())
        for line, order in RUN_RE.findall(text[d.end():end]):
            out.append(f"{date} {line}/{order}")
    return list(dict.fromkeys(out))


NO_SUMMARY_TAG = re.compile(r"\[\s*bez\s+zhrnutia\s*\]", re.I)


def load_watched_evc(for_summary=False):
    """Riadky 'EVČ (Typ) - ID', napr. '215 (T2) - 165'. Typ aj ID sú voliteľné. Riadok so značkou [bez zhrnutia]
    sa sleduje (hlási sa vo výprave), ale do zhrnutia dňa sa nedáva (for_summary=True ho vynechá).
    Vráti [(evč, typ alebo '', id alebo 0)]."""
    out = []
    if os.path.exists(EVC_WATCH_FILE):
        for line in open(EVC_WATCH_FILE, encoding="utf-8-sig"):
            line = line.split("#", 1)[0].strip()
            if NO_SUMMARY_TAG.search(line):
                if for_summary:
                    continue
                line = NO_SUMMARY_TAG.sub("", line).strip()
            m = re.match(r"([^\s(]+)\s*(?:\((.*)\))?\s*(?:[-–—]\s*(\d+))?$", line)
            if m:
                out.append((m.group(1), (m.group(2) or "").strip(), int(m.group(3) or 0)))
            elif line:
                log.warning("watch_evc: nerozumiem riadku %r", line)
    return list(dict.fromkeys(out))


def day_key(record):
    d, m, y = record.split(" ", 1)[0].split(".")
    return int(y), int(m), int(d)


def newest_runs(records):
    """Všetky záznamy s najnovším dátumom ('4.12.2026 9/61'); môže ich byť viac."""
    if not records:
        return []
    top = max(map(day_key, records))
    return [r for r in records if day_key(r) == top]


def new_runs_since(seen, current):
    """Záznamy, ktoré pribudli oproti uloženému stavu. Ak v ten istý deň pribudne ďalšia služba
    (napr. ❄/1 ráno a 9/61 poobede), vráti sa aj tá. Staršie dni (spätné dopisy) sa neohlasujú.
    Výsledok je zoradený od najnovšieho dňa."""
    fresh = [r for r in current if r not in seen]
    if not fresh:
        return []
    floor = max(map(day_key, seen)) if seen else max(map(day_key, current))
    return sorted((r for r in fresh if day_key(r) >= floor), key=day_key, reverse=True)


def load_font(size):
    """Roboto Condensed Medium z priečinka fonts/."""
    from PIL import ImageFont
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except OSError:
        log.error("Chýba font %s", FONT_PATH)
        return ImageFont.load_default(size)


def render_summary(date, rows):
    """Obrázok 'DNEŠNÁ VÝPRAVA'. rows = [{"evc", "runs": [(png|None, linka, poradie)], "note", "bow"}].
    Výška sa prispôsobí počtu vozidiel; dlhý riadok sa zalomí. Vráti PNG (priehľadné pozadie)."""
    from PIL import Image, ImageDraw
    width, content_x, first_y, pitch, bottom = 2000, 493, 333, 178, 160
    f_title, f_evc, f_text, f_order = load_font(140), load_font(146), load_font(122), load_font(124)

    def open_rgba(source):
        im = Image.open(source).convert("RGBA")
        return im.crop(im.getchannel("A").getbbox() or (0, 0) + im.size)

    # rozloženie: každý prvok dostane číslo riadku a x
    items, row_y = [], 0
    for row in rows:
        items.append(("evc", row_y, 96, row))
        x = content_x
        if not row["runs"]:
            items.append(("text", row_y, x, row["note"]))
        for n, (png, line, order) in enumerate(row["runs"]):
            badge = None
            if png:
                badge = open_rgba(io.BytesIO(png))
                round_badge = badge.getpixel((badge.width // 12, badge.height // 12))[3] < 128
                h = 167 if round_badge else 158
                badge = badge.resize((max(1, round(badge.width * h / badge.height)), h), Image.LANCZOS)
            label = run_label(line, order, badge)
            badge_w = badge.width + 14 if badge else 0
            item_w = badge_w + f_order.getlength(label)
            if n:
                if x + 100 + item_w > width - 60:
                    items.append(("comma", row_y, x + 8, None))
                    row_y, x = row_y + 1, content_x
                else:
                    items.append(("comma", row_y, x + 8, None))
                    x += 100
            items.append(("run", row_y, x, (badge, badge_w, label, row["bow"])))
            x += int(item_w)
        row_y += 1

    height = first_y + max(0, row_y - 1) * pitch + bottom
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.text((96, 186), f"DNEŠNÁ VÝPRAVA ({date}):", font=f_title, fill="white", anchor="ls")
    bows = []
    for kind, line_no, x, data in items:
        cy = first_y + line_no * pitch
        if kind == "evc":
            if data["evc"] in EVC_IMAGES:
                number = open_rgba(os.path.join(STYLE_DIR, EVC_IMAGES[data["evc"]]))
                number = number.resize((round(number.width * 112 / number.height), 112), Image.LANCZOS)
                img.alpha_composite(number, (98, cy - 56))
            else:
                draw.text((x, cy + 52), data["evc"], font=f_evc, fill="white", anchor="ls")
        elif kind == "text":
            draw.text((x, cy + 38), data, font=f_text, fill="white", anchor="ls")
        elif kind == "comma":
            draw.text((x, cy + 62), ",", font=f_evc, fill="white", anchor="ls")
        else:
            badge, badge_w, label, bow = data
            if badge:
                img.alpha_composite(badge, (x, cy - badge.height // 2))
                if bow:
                    dx, dy = (13, 27) if badge.height == 167 else (1, 9)
                    bows.append((x + badge.width - dx - 35, cy + badge.height // 2 - dy - 38))
            draw.text((x + badge_w, cy + 36), label, font=f_order, fill="white", anchor="ls")
    if bows:  # mašle navrch, aby ich neprekryl ďalší riadok
        bow = open_rgba(os.path.join(STYLE_DIR, "masla.png"))
        bow = bow.resize((round(bow.width * 76 / bow.height), 76), Image.LANCZOS)
        for pos in bows:
            img.alpha_composite(bow, pos)
    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()


def local_now():
    try:
        return datetime.now(ZoneInfo(TIMEZONE))
    except Exception:  # chýba tzdata
        return datetime.now()


def summary_due(db, now=None):
    now = now or local_now()
    hour, minute = map(int, SUMMARY_FROM.split(":"))
    return (now.hour, now.minute) >= (hour, minute) and meta_get(db, "summary_date") != f"{now.day}.{now.month}.{now.year}"


def compose_badge_image(badge_png, left="", right="", caption=""):
    """Obrázok linky, pred ním text `left` (napr. 'NAD') a za ním text `right` (napr. '/1').
    Vráti PNG, alebo None ak sa to nedá."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        badge = Image.open(io.BytesIO(badge_png)).convert("RGBA")
        if badge.height != BADGE_HEIGHT:
            badge = badge.resize((max(1, round(badge.width * BADGE_HEIGHT / badge.height)), BADGE_HEIGHT),
                                 Image.LANCZOS)
        h = badge.height
        size = int(h * (0.5 if caption and right else 0.74))   # s popisom je poradie menšie
        font = load_font(size)
        stroke, gap = max(1, h // 60), max(4, h // 10)
        texts = [t for t in (left, right) if t]
        boxes = {t: font.getbbox(t, stroke_width=stroke) for t in texts}
        cap_font = load_font(max(8, int(h * 0.17))) if caption and right else None
        cap_box = cap_font.getbbox(caption, stroke_width=max(1, stroke // 2)) if cap_font else None

        def width(t):
            w = boxes[t][2] - boxes[t][0] + stroke
            if cap_box and t == right:
                w = max(w, cap_box[2] - cap_box[0] + stroke)
            return w

        img = Image.new("RGBA", (badge.width + sum(gap + width(t) for t in texts), h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        def put(t, x):
            l, top, _, bottom = boxes[t]
            if cap_box and t == right:   # poradie hore, pod ním popis; celý blok zvislo na stred
                ch, g = cap_box[3] - cap_box[1], max(4, h // 20)
                y0 = (h - ((bottom - top) + g + ch)) // 2
                draw.text((x - l, y0 - top), t, font=font, fill="white", stroke_width=stroke, stroke_fill=(40, 40, 40, 255))
                draw.text((x - cap_box[0], y0 + (bottom - top) + g - cap_box[1]), caption, font=cap_font,
                          fill="white", stroke_width=max(1, stroke // 2), stroke_fill=(40, 40, 40, 255))
                return
            draw.text((x - l, (h - (bottom - top)) // 2 - top), t, font=font,
                      fill="white", stroke_width=stroke, stroke_fill=(40, 40, 40, 255))

        x = 0
        if left:
            put(left, x)
            x += width(left) + gap
        img.paste(badge, (x, 0))
        if right:
            put(right, x + badge.width + gap)
        out = io.BytesIO()
        img.save(out, "PNG")
        return out.getvalue()
    except Exception:
        log.exception("Nepodarilo sa zložiť obrázok linky")
        return None


INSERTED_CAPTION = "VLOŽENÉ PORADIE"


def compose_run_image(badge_png, order, inserted=False):
    """Obrázok linky a vpravo od neho '/poradie' (pri vloženom poradí menšie a pod ním popis)."""
    return compose_badge_image(badge_png, right=f"/{order}" if order else "",
                               caption=INSERTED_CAPTION if inserted and order else "")


def compose_card(badge_png, order, style, inserted=False):
    """Karta 1000x683: podklad, obrázok linky, veľké '/poradie' a navrch textúra. Vráti PNG alebo None."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        bg = style["background"]
        if isinstance(bg, str):
            card = Image.open(os.path.join(STYLE_DIR, bg)).convert("RGBA").resize(CARD_SIZE, Image.LANCZOS)
        else:
            card = Image.new("RGBA", CARD_SIZE, bg + (255,))

        badge = Image.open(io.BytesIO(badge_png)).convert("RGBA")
        badge = badge.crop(badge.getchannel("A").getbbox() or (0, 0) + badge.size)
        x, y, w, h = style["box"]
        scale = min(w / badge.width, h / badge.height)
        badge = badge.resize((round(badge.width * scale), round(badge.height * scale)), Image.LANCZOS)
        card.alpha_composite(badge, (x + (w - badge.width) // 2, y + (h - badge.height) // 2))

        draw = ImageDraw.Draw(card)
        text, stroke = f"/{order}", 8
        left, right, top, bottom = 568, 975, 236, 534      # priestor pre poradie
        cap_font = cap_box = None
        if inserted and order:   # poradie menšie hore, pod ním popis
            cap_h = 70
            bottom -= cap_h + 14
            cap_font = load_font(60)
            while cap_font.size > 20 and cap_font.getlength(INSERTED_CAPTION) > right - left:
                cap_font = load_font(cap_font.size - 2)
            cap_box = cap_font.getbbox(INSERTED_CAPTION, stroke_width=3)
        size = 240 if cap_box else 360   # vložené poradie je menšie
        while True:  # čo najväčšie písmo, ktoré sa zmestí (dlhšie poradie = menšie písmo)
            font = load_font(size)
            box = font.getbbox(text, stroke_width=stroke)
            if size <= 80 or (box[2] - box[0] <= right - left and box[3] - box[1] <= bottom - top):
                break
            size -= 4
        if order:   # bez poradia (napr. 'ZV-A/') sa vpravo nič nepíše
            draw.text((left - box[0], (top + bottom - (box[3] - box[1])) // 2 - box[1]), text, font=font,
                      fill="white", stroke_width=stroke, stroke_fill=(10, 10, 10, 255))
            if cap_box:
                cy = (top + bottom + box[3] - box[1]) // 2 + 20
                draw.text((left - cap_box[0], cy - cap_box[1]), INSERTED_CAPTION, font=cap_font,
                          fill="white", stroke_width=3, stroke_fill=(10, 10, 10, 255))

        texture = Image.open(os.path.join(STYLE_DIR, style["texture"])).convert("RGBA")
        card.alpha_composite(texture.resize(CARD_SIZE, Image.LANCZOS))
        out = io.BytesIO()
        card.convert("RGB").save(out, "PNG", optimize=True)
        return out.getvalue()
    except Exception:
        log.exception("Nepodarilo sa zložiť kartu výpravy")
        return None


def run_label(line, order, badge):
    """Popis vypravenia na obrázku zhrnutia: s obrázkom linky len '/poradie', inak 'linka/poradie'; poradie môže chýbať."""
    if badge:
        return f"/{order}" if order else ""
    return f"{line}/{order}" if order else str(line)


def run_card(badge, date, line, order, style, heading="Nové vypravenie", inserted=False):
    """Text a obrázok oznámenia o vypravení. style = vzhľad karty z CARD_STYLES (napr. vianočný podklad)
    alebo None; bez neho sa nakreslí jednoduchý obrázok linky s poradím. Vráti (text, png | None)."""
    image = None
    if badge and style:
        image = compose_card(badge, order, style, inserted)
    if badge and image is None:
        image = compose_run_image(badge, order, inserted)
    text = f"{heading}: **{date}**" + (" (vložené poradie)" if inserted and order else "")
    if image is None:
        image = badge
        text += (f", poradie **{order}**" if order else "") if badge else f", linka **{line}/{order}**" if order else f", linka **{line}**"
    return text, image


def norm_type(t):
    return " ".join((t or "").split()).casefold()


# typ vozidla podľa EVČ (od, do, typ); prvá zhoda platí. '*' v type sa zobrazí ako čiarka.
EVC_TYPE_RANGES = [
    (1800, 1899, "SOR NB 18"), (4200, 4299, "SOR NB 18"), (3500, 3599, "SOR NS 18"), (2500, 2599, "SOR NS 12"),
    (1020, 1030, "SOR NB 12"), (2020, 2060, "SOR NB 12"), (1041, 1070, "Iveco Urbanway 12M"),
    (4900, 4999, "Mercedes-Benz CapaCity"), (2400, 2499, "Iveco Urbanway 10*5M"),
    (6800, 6899, "Škoda 31 Tr SOR"), (6101, 6119, "Škoda 30 TrDG SOR"), (6000, 6099, "Škoda 30 Tr SOR"),
    (6120, 6140, "SOR TNS 12"), (6700, 6799, "Škoda 27 Tr Solaris"), (6900, 6999, "megatbus"),
    (3400, 3499, "SOR NSG 18"), (7400, 7499, "Škoda 29T ForCity Plus"), (7500, 7599, "Škoda 30T ForCity Plus"),
    (7700, 7899, "T3"), (7900, 7999, "T6"), (7000, 7199, "K2"), (1908, 1908, "minisrot"),
    (1910, 1920, "Solaris Urbino 8"), (3200, 3299, "Solaris New Urbino 18"), (3300, 3399, "Otokar Kent C 18"),
    (2000, 2015, "Solaris Urbino 10"),
    (2200, 2299, "SOR NB 18"), (3000, 3099, "SOR NS 12 Electric"), (2600, 2605, "Solaris Urbino 12 Hydrogen"),
    (2610, 2614, "Otokar e-Kent C 12"),
]


def vehicle_type(evc):
    """Typ vozidla podľa evidenčného čísla (EVC_TYPE_RANGES), alebo '' keď ho nepoznám."""
    m = re.fullmatch(r"#?(\d{4})", str(evc or "").strip())
    if m:
        n = int(m[1])
        for lo, hi, typ in EVC_TYPE_RANGES:
            if lo <= n <= hi:
                return typ.replace("*", ",")
    return ""


def label_of(evc, typ, vid=0):
    typ = typ or vehicle_type(evc)
    base = f"{evc} ({typ})" if typ else evc
    return f"{base} - {vid}" if vid else base


def resolve_watched(db, for_summary=False):
    """Pre každý riadok z watch_evc nájde vozidlá. Vráti [((evč, typ, id), zhody, všetky s tým evč)]."""
    by_evc, by_id = {}, {}
    for vid, state in db.execute("SELECT id, state FROM vehicles WHERE missing=0 AND state IS NOT NULL"):
        data = json.loads(state)
        by_evc.setdefault(evc_of(data), []).append((vid, data))
        by_id[vid] = data
    out = []
    for evc, typ, wanted in load_watched_evc(for_summary):
        same = by_evc.get(evc, [])
        if wanted:  # ID má prednosť pred EVČ a typom
            hits = [(wanted, by_id[wanted])] if wanted in by_id else []
        elif typ:
            hits = [x for x in same if norm_type(x[1]["specs"].get("Typ")) == norm_type(typ)]
        else:
            hits = same if len(same) == 1 else []  # viac vozidiel s rovnakým EVČ -> treba typ alebo ID
        out.append(((evc, typ, wanted), hits, same))
    return out


# názvy "liniek" z výpravy (bez diakritiky, medzier a pomlčiek) -> súbor v line_images/
LOCAL_IMG_ALIASES = {"h29": "H29", "r": "R", "namrazovkat": "NAMRAZOVKA-T", "h130a": "H130-A", "h130t": "H130-T",
                     "h130e": "H130-E", "autoskola": "AUTOSKOLA", "objednavka": "OBJEDNAVKA",
                     "nahradnyvoz": "NAHRADNY-VOZ", "nv": "NAHRADNY-VOZ"}


def line_key(line):
    folded = "".join(c for c in unicodedata.normalize("NFKD", line or "") if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", folded.casefold())


def local_line_image(line):
    name = LOCAL_IMG_NAMES.get(line) or LOCAL_IMG_ALIASES.get(line_key(line)) or line.upper()
    if not re.fullmatch(r"[\w-]+", name):
        return None
    path = os.path.join(LOCAL_IMG_DIR, f"{name}.png")
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


COMMONS_GAP = float(os.getenv("COMMONS_GAP", "0.6"))   # minimálny odstup medzi požiadavkami na Wikimedia Commons (s)
_commons = {"lock": None, "last": 0.0}


PAIR_LINE_RE = re.compile(r"(\S+?)\+\((\S+?)\)")   # '90+(192)' = linka 90 a malá linka 192 (vedľa/pod ňou)


def compose_pair_badge(main_png, small_png):
    """Veľká ikona linky a vpravo dole od nej malá (tretina výšky), napr. 90 a pri nej 192. Vráti PNG alebo None."""
    try:
        from PIL import Image
        def prep(png, h):
            im = Image.open(io.BytesIO(png)).convert("RGBA")
            im = im.crop(im.getchannel("A").getbbox() or (0, 0) + im.size)
            return im.resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)
        big = prep(main_png, 200)
        small = prep(small_png, 66)
        gap = 8
        img = Image.new("RGBA", (big.width + gap + small.width, big.height + small.height - 20), (0, 0, 0, 0))
        img.alpha_composite(big, (0, 0))
        img.alpha_composite(small, (big.width + gap, big.height - 20))
        out = io.BytesIO()
        img.save(out, "PNG")
        return out.getvalue()
    except Exception as e:
        log.warning("Zloženie dvojice liniek zlyhalo: %r", e)
        return None


async def load_line_image(session, line):
    pair = PAIR_LINE_RE.fullmatch(line or "")
    if pair:   # '90+(192)': obe ikony ako inde (line_images/, inak Commons) a zložia sa do jednej
        main, small = (await load_line_image(session, pair[1]), await load_line_image(session, pair[2]))
        return compose_pair_badge(main, small) if main and small else main
    local = local_line_image(line)
    if local:
        return local
    name = LINE_IMG_NAMES.get(line.upper(), line)
    if _commons["lock"] is None:
        _commons["lock"] = asyncio.Lock()
    for attempt in range(4):
        try:
            async with _commons["lock"]:   # po jednej s odstupom, inak Commons vracia 429 (príliš veľa požiadaviek)
                wait = _commons["last"] + COMMONS_GAP - time.monotonic()
                if wait > 0:
                    await asyncio.sleep(wait)
                try:
                    r = await session.get(LINE_IMG_URL.format(line=quote(name)))
                finally:
                    _commons["last"] = time.monotonic()
            async with r:
                if r.status == 200 and r.content_type.startswith("image/") and "svg" not in r.content_type:
                    return await r.read()
                if r.status in (429, 500, 502, 503, 504) and attempt < 3:
                    try:
                        delay = min(float(r.headers.get("Retry-After", "")), 30)
                    except ValueError:
                        delay = 2 * (attempt + 1)
                    log.info("Obrázok linky %s: HTTP %s, skúsim znova o %.0f s", line, r.status, delay)
                    await asyncio.sleep(delay)
                    continue
                log.warning("Obrázok linky %s: HTTP %s %s", line, r.status, r.content_type)
                return None
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            log.warning("Obrázok linky %s: %r", line, e)
            return None
    return None


async def fetch_line_image(session, line, cache):
    """Obrázok linky; súbežné požiadavky na tú istú linku čakajú na jeden download.
    Neúspech sa nekešuje, nabudúce sa skúsi znova."""
    task = cache.get(line)
    if task is None:
        task = cache[line] = asyncio.ensure_future(load_line_image(session, line))
    data = await task
    if data is None and cache.get(line) is task:
        del cache[line]
    return data


def current_evc(text):
    """'215 do 1975; 230II 1976 – 1983; 7230 1983 – 1995; 215 od 1995' -> '215' (aktuálne číslo).
    Pri jedinom čísle ('7402' alebo '#7402') vráti to číslo."""
    parts = [p.strip().lstrip("#").strip() for p in re.split(r"[;\n]", text or "")]
    parts = [p for p in parts if p]
    if not parts:
        return ""
    current = [p for p in parts if re.search(r"\bod\s+\d{4}\b", p)]
    return (current[-1] if current else parts[-1]).split()[0]


def evc_of(state):
    return current_evc(state["specs"].get(EVC_KEY))


def parse_vehicle(page_html):
    """Vráti dict so stavom vozidla alebo None, ak stránka nie je stránka vozidla."""
    soup = BeautifulSoup(page_html, "html.parser")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()

    # --- všetky kolonky z tabuľky vozidla (aj vypravenia, tie sa ukladajú zvlášť)
    specs, dispatch = {}, []
    for label, cell in spec_rows(soup):
        if label.startswith("Posledné záznamy"):
            for img in cell.find_all("img"):  # linka môže byť obrázok s alt textom
                img.replace_with(f" {(img.get('alt') or img.get('title') or '').strip()} ")
            dispatch = parse_dispatch(clean(cell))
        else:
            specs[label] = cell_value(cell)
    if not specs.get(EVC_KEY):
        return None

    title = soup.title.get_text(strip=True).split(" • ")[0] if soup.title else ""

    return {"title": title, "specs": specs, "dispatch": dispatch}


NAD_ROW_RE = re.compile(
    r"(?P<date>\b\d{1,2}\.\d{1,2}\.\d{4})\s+(?P<line>[A-Za-z0-9❄][\w-]{0,9})\s+(?P<order>\d{1,3})\s+"
    r"(?P<vehicle>[\w#/-]{1,12})(?P<rest>.*?)(?=\b\d{1,2}\.\d{1,2}\.\d{4}\b|\Z)", re.S)


def parse_line_search(page_html, line):
    """Výsledky vyhľadávania výprav pre jednu linku: (záznamy, našla sa tabuľka s výsledkami).
    Stĺpce: Dátum, Linka, Poradie, Vozidlo, Atypická výprava. Parser číta text tabuľky riadok po riadku,
    takže nezáleží, či je to <table> alebo iné rozloženie. Záznam = dict(date, line, order, vehicle, atypical)."""
    soup = BeautifulSoup(page_html, "html.parser")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    scope = None
    for table in soup.find_all("table"):
        txt = table.get_text(" ")
        if "Atypick" in txt or ("Dátum" in txt and "Poradie" in txt):
            scope = table
            break
    text = " ".join((scope or soup).get_text(" ").split())
    rows = list(NAD_ROW_RE.finditer(text))
    has_table = scope is not None or "Atypická výprava" in text or bool(rows)
    out = []
    for m in rows:
        if m["line"].upper() != line.upper():
            continue
        atypical = m["rest"].strip()[:80] if scope is not None else ""
        if re.fullmatch(r"[\s\-–—]*", atypical):
            atypical = ""
        out.append({"date": m["date"], "line": m["line"].upper(), "order": int(m["order"]),
                    "vehicle": m["vehicle"], "atypical": atypical})
    return out, has_table


BROWSER_UA = os.getenv("BROWSER_UA", "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                                      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
CHROME_PATH = os.getenv("CHROME_PATH", "")               # voliteľne: cesta k Chrome/Chromium


class PageRenderer:
    """Otvorí stránku v bezhlavom prehliadači (Playwright), počká na JavaScript a vráti výsledné HTML.
    Prehliadač sa spustí až pri prvom použití a zdieľa sa pre všetky linky. Vyžaduje balík playwright
    a nainštalovaný Chrome (na GitHub Actions ubuntu-latest je predinštalovaný) alebo `playwright install chromium`."""

    def __init__(self):
        self.pw = self.browser = None
        self.failed = False

    async def start(self):
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            log.warning("Playwright nie je nainštalovaný (pip install playwright) - stránky s JavaScriptom neprečítam")
            self.failed = True
            return
        self.pw = await async_playwright().start()
        attempts = [{"executable_path": CHROME_PATH}] if CHROME_PATH else []
        attempts += [{"channel": "chrome"}, {}]   # nainštalovaný Chrome, potom Chromium od Playwrightu
        for opts in attempts:
            try:
                self.browser = await self.pw.chromium.launch(args=["--no-sandbox"], **opts)
                return
            except Exception as e:
                log.info("Prehliadač %s sa nespustil: %s", opts or "chromium", str(e).splitlines()[0])
        log.warning("Nepodarilo sa spustiť žiadny prehliadač (skús `playwright install chromium`)")
        self.failed = True

    async def get(self, url, ready_text="Atypick", timeout_s=30):
        if self.failed:
            return None
        try:
            if self.browser is None:
                await self.start()
                if self.failed:
                    return None
            page = await self.browser.new_page(user_agent=BROWSER_UA, locale="sk-SK")
            try:
                try:
                    await page.goto(url, wait_until="networkidle", timeout=timeout_s * 1000)
                except Exception:  # networkidle sa niekedy nedosiahne (reklamy); skúsime aj tak
                    log.info("Stránka %s sa do konca nenačítala, čítam, čo je", url)
                try:
                    await page.wait_for_function(f"document.body && document.body.innerText.includes('{ready_text}')",
                                                 timeout=10000)
                except Exception:
                    pass
                return await page.content()
            finally:
                await page.close()
        except Exception:
            log.exception("Vykreslenie stránky %s zlyhalo", url)
            return None

    async def close(self):
        try:
            if self.browser:
                await self.browser.close()
            if self.pw:
                await self.pw.stop()
        except Exception:
            log.exception("Zatvorenie prehliadača zlyhalo")
        self.pw = self.browser = None


def nad_section(line, order):
    """Úsek, na ktorom NAD jazdila podľa čísla poradia, alebo None."""
    for lo, hi, name in NAD_SECTIONS.get(line.upper(), ()):
        if lo <= order <= hi:
            return name
    return None


def nad_text(line, order, vehicle, date, atypical=""):
    """Text hlásenia NAD: úsek podľa poradia (NAD_SECTIONS), pri linkách s náhodným poradím hláška z NAD_NOTES."""
    section = nad_section(line, order)
    if line in NAD_NOTES:  # linky s náhodným poradím: hláška namiesto úseku
        where = f"jazdí: {NAD_NOTES[line]}"
    elif section:
        where = f"jazdila v úseku **{section}**"
    else:
        where = f"jazdila (poradie {order} nemá priradený úsek)"
    text = f"NAD **{line}** {where}\n🚌 vozidlo **{vehicle}**, poradie **{order}**, {date}"
    if atypical:
        text += f"\nAtypická výprava: {atypical}"
    return text


def today_str():
    try:
        now = datetime.now(ZoneInfo(TIMEZONE))
    except Exception:  # chýba tzdata
        now = datetime.now()
    return f"{now.day}.{now.month}.{now.year}"


def diff_vehicle(old, new):
    """Zmeny sledovaných kolóniek. Ostatné sa len ukladá."""
    out = []
    for k in TRACKED_FIELDS:
        before, after = old["specs"].get(k), new["specs"].get(k)
        if before != after:
            out.append(f"🛠 **{k}:** {before or '—'} → {after or '—'}")
    return out


# ----------------------------------------------------------------------------- vianočná výprava (dpb.sk/vianoce)
XMAS_URL = os.getenv("XMAS_URL", "https://dpb.sk/vianoce#cestovne-poriadky")
XMAS_FROM = os.getenv("XMAS_FROM", "05:40")        # automaticky pri prvom prebudení po tomto čase ...
XMAS_TO = os.getenv("XMAS_TO", "12:00")            # ... najneskôr do tohto
XMAS_DEBUG = "xmas_debug.html"                     # uložená stránka, keď sa niečo nepodarí prečítať
XMAS_TYPES = ("Električka", "Trolejbus", "Autobus")  # stĺpce tabuľky na stránke
XMAS_MAX_DAYS = 10                                 # viac dní sa pošle ako ďalšia správa s ďalšou tabuľkou
XMAS_COLUMNS = ("215", "7402", "6833", "4927")     # stĺpce nášho obrázka
XMAS_LOGO = "logo_vianoce.png"                     # logo Bratislavské Vianoce (styles/) v ľavom hornom rohu tabuľky
DAY_NAMES = ("Pondelok", "Utorok", "Streda", "Štvrtok", "Piatok", "Sobota", "Nedeľa")

# nahradí obrázky (emoji vločka) textom a nájde riadky tabuľky: prvá bunka je dátum
XMAS_PREPARE_JS = r"""() => {
  for (const img of document.querySelectorAll('img[alt]'))
    if (/[❄-❆]/.test(img.alt)) img.replaceWith(document.createTextNode(img.alt));
  const isDate = t => /^\s*\d{1,2}\.\s?\d{1,2}\.\s?\d{4}\s*$/.test(t);
  const rows = [...document.querySelectorAll('body *')].filter(
    e => e.children.length >= 4 && isDate(e.children[0].textContent));
  return rows.map((row, r) => {
    const cells = [1, 2, 3].map(c => {
      const cell = row.children[c];
      let items = [...cell.querySelectorAll('button, a, [role=button], [onclick], [tabindex]')];
      items = items.filter(e => !items.some(o => o !== e && e.contains(o)));
      if (!items.length) items = [...cell.querySelectorAll('*')].filter(e => /Linka|[❄-❆]|historick/i.test(e.textContent)
                                   && ![...e.children].some(k => /Linka|[❄-❆]/i.test(k.textContent)));
      items.forEach((e, i) => e.setAttribute('data-xm', `${r}-${c}-${i}`));
      return {text: cell.innerText, items: items.length,
              itemTexts: items.map(e => (e.innerText || e.textContent || e.getAttribute('aria-label') || e.title || '')
                                        .replace(/[\u200b\ufe0f]/g, ''))};
    });
    return {date: row.children[0].textContent.replace(/\s/g, ''), cells};
  });
}"""


def parse_xmas_cell(text):
    """'Linka 4, ❄️ historická' -> [{'line': '4', ...}, {'line': '❄', 'historic': True}]"""
    text = re.sub("[❅❆]", "❄", (text or "").replace("️", ""))
    out = []
    for part in re.split(r"[,;▸►▶‣▾▼]|\n", text):
        part = " ".join(part.split())
        if not part:
            continue
        morning = bool(re.search(r"\br[áa]no\b", part, re.I))
        historic = bool(re.search(r"historick", part, re.I))
        name = re.sub(r"\([^)]*\)|historick\w*|\bLinka\b", " ", part, flags=re.I).strip()
        if "❄" in name or (not name and re.search(r"\bLinka\b", part, re.I)):
            line = "❄"          # vločka môže byť aj ikona bez textu
        elif re.fullmatch(r"X?\d{1,3}", name, re.I):
            line = name.upper()
        else:
            if out:             # 'historická' / '(ráno)' na samostatnom riadku patrí k predošlej linke
                out[-1]["morning"] |= morning
                out[-1]["historic"] |= historic
            continue
        out.append({"line": line, "morning": morning, "historic": historic,
                    "order": "1" if line == "❄" else None})   # vločka je vždy /1
    return out


def _fold(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(c)).casefold()


def find_poradie(body, date, typ, line):
    """V rozkliknutom paneli '5.12.2026 · Trolejbus · Linka 72 (poradie 8)' nájde poradie.
    Typ vozidla sa porovnáva bez diakritiky; za poradím môže nasledovať '(ráno)', '❄ historická' a pod."""
    d, m, y = date.split(".")[:3]
    pattern = (rf"{int(d)}\.\s?{int(m)}\.\s?{y}\s*[·•|–-]\s*([^·•|–\n]{{3,25}}?)\s*[·•|–-]"
               rf"(.{{0,80}}?)\(\s*poradie\s*([^)]*)\)")
    for kind, title, order in re.findall(pattern, body, re.S | re.I):
        if _fold(kind)[:4] != _fold(typ)[:4]:
            continue
        if re.search(rf"(?<![\dX]){re.escape(line)}(?!\d)", title, re.I):
            numbers = re.findall(r"\d+", order)
            if numbers:
                return "+".join(numbers)
    return None


def find_poradie_loose(before, after):
    """Zálohový spôsob: z textu, ktorý po kliknutí pribudol na stránke, vytiahne 'poradie N'."""
    seen = set(before.splitlines())
    added = "\n".join(l for l in after.splitlines() if l not in seen)
    m = re.search(r"poradie\s*:?\s*(\d+(?:\s*[,+/]\s*\d+)*)", added, re.I)
    return "+".join(re.findall(r"\d+", m.group(1))) if m else None


def click_candidates(entries, index, item_texts):
    """Poradie klikateľných prvkov v bunke, na ktoré sa oplatí kliknúť kvôli položke `index`.
    Električková bunka býva jedno spoločné tlačidlo ('Linka 4, ❄ historická'), preto sa prvok
    s vločkou nevyraďuje. Najprv idú prvky s číslom linky v texte, potom ostatné."""
    line = entries[index]["line"]
    if line == "❄":
        return []
    snow = lambda t: "❄" in re.sub("[❅❆]", "❄", t or "")
    pattern = re.compile(rf"(?<![\w]){re.escape(line)}(?!\d)", re.I)
    first = [i for i, t in enumerate(item_texts) if pattern.search(t or "")]
    plain = [i for i, t in enumerate(item_texts) if i not in first and not snow(t)]
    rest = [i for i in range(len(item_texts)) if i not in first and i not in plain]
    return (first + plain + rest)[:4]


def xmas_assign(tram, trolley, bus):
    """Rozdelí linky medzi vozidlá: historická položka = 215, ostatné električkové = 7402."""
    def label(entries):
        entries = sorted(entries, key=lambda e: not e["morning"])
        split = len(entries) > 1 and any(e["morning"] for e in entries)
        return [dict(e, prefix=("R:" if e["morning"] else "V:") if split else ("R:" if e["morning"] else ""))
                for e in entries]

    return {"215": label([e for e in tram if e["historic"]]),
            "7402": label([e for e in tram if not e["historic"]]),
            "6833": label(trolley), "4927": label(bus)}


async def xmas_diag(page):
    """Keď sa tabuľka nenájde: do logu vypíše, čo je na stránke (rámce, text, okolie dátumu), aby bolo vidieť zmenu."""
    try:
        log.info("XMAS diag: adresa %s, názov %r, rámce: %s", page.url, await page.title(), [f.url for f in page.frames])
        for f in page.frames:
            info = await f.evaluate("""() => {
              const el = [...document.querySelectorAll('body *')].find(e => e.children.length === 0 &&
                         /^\\s*\\d{1,2}\\.\\s?\\d{1,2}\\.\\s?\\d{4}\\s*$/.test(e.textContent));
              let anc = el, chain = [];
              for (let i = 0; el && anc && i < 5; i++, anc = anc.parentElement)
                chain.push(anc.tagName + '.' + (anc.className || '') + ' [' + anc.children.length + ' detí]');
              const row = el && (el.closest('tr') || el.parentElement.parentElement);
              return {text: document.body.innerText.slice(0, 1500), dateElement: !!el, chain,
                      rowHtml: row ? row.outerHTML.slice(0, 1800) : null,
                      tables: document.querySelectorAll('table').length, cookie: /cookie|súhlas/i.test(document.body.innerText)};
            }""")
            log.info("XMAS diag rámec %s: %s", f.url, json.dumps(info, ensure_ascii=False)[:4500])
    except Exception:
        log.exception("XMAS diag zlyhala")


async def scrape_xmas(renderer):
    """Otvorí dpb.sk/vianoce, prečíta tabuľku a rozklikaním zistí poradia.
    Vráti (riadky, zoznam problémov)."""
    if not XMAS_DPB_ENABLED:
        return [], ["čítanie dpb.sk/vianoce je vypnuté"]
    if renderer.browser is None:
        await renderer.start()
    if renderer.failed:
        return [], ["nepodarilo sa spustiť prehliadač (Playwright)"]
    page = await renderer.browser.new_page(user_agent=BROWSER_UA, locale="sk-SK",
                                           viewport={"width": 1300, "height": 900})
    try:
        try:
            await page.goto(XMAS_URL, wait_until="networkidle", timeout=45000)
        except Exception:
            log.info("Vianočná stránka sa do konca nenačítala, čítam, čo je")
        frame, table = page.main_frame, []
        for _ in range(15):  # tabuľku môže doplniť JavaScript, prípadne je vo vloženom rámci
            for f in page.frames:
                try:
                    table = await f.evaluate(XMAS_PREPARE_JS)
                except Exception:
                    continue
                if table:
                    frame = f
                    break
            if table:
                break
            await page.wait_for_timeout(1000)
        rows, problems = [], []
        for r, raw in enumerate(table):
            columns = []
            for c, cell in enumerate(raw["cells"], start=1):
                entries = parse_xmas_cell(cell["text"])
                for i, entry in enumerate(entries):
                    if entry["order"] is not None:      # vločka: vždy /1, nerozklikáva sa
                        continue
                    # každý deň sa linka rozklikne znova: poradie je vždy inde a na inej linke
                    for item in click_candidates(entries, i, cell.get("itemTexts") or []):
                        try:  # klik cez JavaScript, aby neprekážala napr. cookie lišta
                            before = await frame.evaluate("() => document.body.innerText")
                            await frame.evaluate("id => document.querySelector(`[data-xm='${id}']`).click()",
                                                 f"{r}-{c}-{item}")
                            for _ in range(16):
                                await page.wait_for_timeout(250)
                                body = await frame.evaluate("() => document.body.innerText")
                                entry["order"] = (find_poradie(body, raw["date"], XMAS_TYPES[c - 1], entry["line"])
                                                  or find_poradie_loose(before, body))
                                if entry["order"]:
                                    break
                        except Exception:
                            log.exception("Klik na %s linku %s zlyhal", raw["date"], entry["line"])
                        if entry["order"]:
                            break
                    if entry["order"] is None:
                        problems.append(f"{raw['date']} {XMAS_TYPES[c - 1]} linka {entry['line']}: poradie som neprečítal")
                columns.append(entries)
            rows.append({"date": raw["date"], **xmas_assign(*columns)})
        if not rows:
            title = (await page.title() or "").lower()
            if "cloudflare" in title or "attention required" in title or "just a moment" in title:
                problems.append("dpb.sk ma zablokoval (Cloudflare 'Sorry, you have been blocked' pre servery GitHubu). "
                                "Tabuľku zatiaľ zadaj ručne cez xmas_manual.")
            else:
                problems.append("tabuľku s dátumami som na stránke nenašiel")
            await xmas_diag(page)
        if problems:
            with open(XMAS_DEBUG, "w", encoding="utf-8") as f:
                f.write(await frame.content())
        return rows, problems
    finally:
        await page.close()


def render_xmas(rows, images):
    """Tabuľka 'VIANOČNÁ VÝPRAVA'. images = {linka: PNG alebo None}. Výška podľa počtu dní."""
    from PIL import Image, ImageDraw
    xs = (3, 403, 801, 1200, 1598, 1996)
    top, head_h, row_h = 255, 171, 164
    height = top + head_h + row_h * len(rows) + 4
    img = Image.new("RGBA", (2000, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    def short(date):
        d, m = date.split(".")[:2]
        return f"{int(d)}.{int(m)}"

    title = f"VIANOČNÁ VÝPRAVA ({short(rows[0]['date'])}-{short(rows[-1]['date'])}):"
    size = 134
    while load_font(size).getlength(title) > 1900:
        size -= 2
    draw.text((1000, 183), title, font=load_font(size), fill="white", anchor="ms")

    ys = [top, top + head_h] + [top + head_h + row_h * (i + 1) for i in range(len(rows))]
    for y in ys:
        draw.line((0, y, 1999, y), fill="white", width=7)
    for x in xs:
        draw.line((x, top, x, ys[-1] + 3), fill="white", width=7)

    def open_rgba(source):
        im = Image.open(source).convert("RGBA")
        return im.crop(im.getchannel("A").getbbox() or (0, 0) + im.size)

    head_cy = top + head_h // 2
    logo_path = os.path.join(STYLE_DIR, XMAS_LOGO)       # logo v hlavičke stĺpca s dátumami
    if os.path.exists(logo_path):
        logo = open_rgba(logo_path)
        scale = min((xs[1] - xs[0] - 60) / logo.width, (head_h - 30) / logo.height, 1)
        logo = logo.resize((max(1, round(logo.width * scale)), max(1, round(logo.height * scale))), Image.LANCZOS)
        img.alpha_composite(logo, ((xs[0] + xs[1] - logo.width) // 2, head_cy - logo.height // 2))
    else:
        log.warning("Chýba logo %s", logo_path)
    for col, evc in enumerate(XMAS_COLUMNS, start=1):
        cx = (xs[col] + xs[col + 1]) // 2
        if evc in EVC_IMAGES:
            number = open_rgba(os.path.join(STYLE_DIR, EVC_IMAGES[evc]))
            number = number.resize((round(number.width * 110 / number.height), 110), Image.LANCZOS)
            img.alpha_composite(number, (cx - number.width // 2, head_cy - 55))
        else:
            draw.text((cx, head_cy + 52), evc, font=load_font(148), fill="white", anchor="ms")

    def draw_entry(entry, left, right, cy, badge_h, font_size, prefix_x=None):
        font = load_font(font_size)
        png = images.get(entry["line"])
        badge, label = None, (f"/{entry['order']}" if entry["order"] else ("" if entry["order"] == "" else "/?"))
        if png:
            badge = open_rgba(io.BytesIO(png))
            badge = badge.resize((max(1, round(badge.width * badge_h / badge.height)), badge_h), Image.LANCZOS)
        else:
            label = f"{entry['line']}{label}"
        gap = badge_h // 9 if badge else 0
        total = (badge.width if badge else 0) + gap + font.getlength(label)
        x = int((left + right - total) / 2)
        if entry["prefix"]:
            px = left + 28
            draw.text((px, cy + font_size * 0.36), entry["prefix"], font=font, fill="white", anchor="ls")
            x = max(x, int(px + font.getlength(entry["prefix"]) + 30)) if prefix_x is None else prefix_x
        if badge:
            img.alpha_composite(badge, (x, cy - badge.height // 2))
            x += badge.width + gap
        draw.text((x, cy + font_size * 0.36), label, font=font, fill="white", anchor="ls")

    for i, row in enumerate(rows):
        y0, y1 = ys[i + 1], ys[i + 2]
        cy = (y0 + y1) // 2
        dx = (xs[0] + xs[1]) // 2
        d, m, y = (int(v) for v in row["date"].split(".")[:3])
        draw.text((dx, y0 + 56), DAY_NAMES[datetime(y, m, d).weekday()], font=load_font(54),
                  fill="white", anchor="ms")          # aký je to deň (nad dátumom)
        draw.text((dx, y0 + 143), short(row["date"]) + ".", font=load_font(100),
                  fill="white", anchor="ms")
        for col, evc in enumerate(XMAS_COLUMNS, start=1):
            left, right, entries = xs[col], xs[col + 1], row[evc]
            if not entries:  # v ten deň nejazdí -> preškrtnuté
                draw.line((left, y0, right, y1), fill="white", width=6)
            elif len(entries) == 1:
                prefixed = bool(entries[0]["prefix"])
                draw_entry(entries[0], left, right, cy, 100 if prefixed else 127, 76 if prefixed else 90)
            else:
                step = (row_h - 12) // len(entries)
                h = min(70, step - 6)
                for n, entry in enumerate(entries):
                    draw_entry(entry, left, right, y0 + 8 + step * n + step // 2, h, int(h * 0.97),
                               prefix_x=left + 125 if entry["prefix"] else None)
    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()


XMAS_IMAGE_LINE = {"40": "61"}   # vo vianočnej výprave sa pri linke 40 zobrazí obrázok linky 61


def xmas_season(now):
    return (now.month, now.day) >= (11, 20) or (now.month, now.day) <= (1, 7)


# Čítanie tabuľky z dpb.sk/vianoce je VYPNUTÉ (dpb.sk blokuje požiadavky z GitHubu). Zapnutie: XMAS_DPB_ENABLED=1.
# Vianočnú výpravu je dovtedy možné zostaviť ručne (xmas_manual), bez akejkoľvek požiadavky na dpb.sk.
XMAS_DPB_ENABLED = os.getenv("XMAS_DPB_ENABLED", "0").strip().lower() in ("1", "true", "yes", "on")
XMAS_RETRY_H = float(os.getenv("XMAS_RETRY_H", "3"))   # odstup medzi automatickými pokusmi, keď sa čítanie nepodarilo


def xmas_due(db, now=None):
    now = now or local_now()
    try:   # po nepodarenom pokuse sa automatika odmlčí (nezahlcovať dpb.sk, ktorý za to môže blokovať)
        recent = time.time() - float(meta_get(db, "xmas_try") or 0) < XMAS_RETRY_H * 3600
    except ValueError:
        recent = False
    return (XMAS_DPB_ENABLED and xmas_season(now) and XMAS_FROM <= now.strftime("%H:%M") < XMAS_TO
            and meta_get(db, "xmas_date") != now.strftime("%Y-%m-%d") and not recent)


XMAS_DATE_RE = re.compile(r"(?<!\d)(\d{1,2}\.\s?\d{1,2}\.\s?\d{4})(?!\d)")
XMAS_TYPE_RE = re.compile(r"(?<![A-Za-z])([ETA])\s*:", re.I)


def parse_xmas_segment(text):
    """'4/14, :snowflake: historická, 3/11 (ráno)' -> záznamy {line, order, morning, historic}.
    Vločka je vždy historická električka (/1, ak nemá iné poradie); poradie môže byť aj 14+15 alebo chýbať."""
    out = []
    for part in re.split(r"[,;]|\n", text or ""):
        part = re.sub(":snowflake:|[❅❆]", "❄", part.replace("\ufe0f", ""), flags=re.I)
        part = " ".join(part.split())
        if not part:
            continue
        morning = bool(re.search(r"\br[áa]no\b", part, re.I))
        historic = bool(re.search(r"historick", part, re.I))
        core = re.sub(r"\([^)]*\)|historick\w*|\br[áa]no\b|\bLinka\b", " ", part, flags=re.I)
        core = " ".join(core.split())
        if not core:                      # 'historická' / '(ráno)' samostatne patrí k predošlej linke
            if out:
                out[-1]["morning"] |= morning
                out[-1]["historic"] |= historic
            continue
        m = re.fullmatch(r"(❄|[A-Za-z0-9][A-Za-z0-9-]*?)\s*(?:/\s*(\d+(?:\s*\+\s*\d+)*)?)?", core)
        if not m:
            raise ValueError(f"'{part}' nerozumiem. Použi tvar linka/poradie, napr. 4/14, 32/4 alebo :snowflake: historická.")
        line, order = m[1], re.sub(r"\s", "", m[2] or "")
        if line != "❄":
            line = line.upper()
        else:
            order, historic = order or "1", True
        out.append({"line": line, "order": order, "morning": morning, "historic": historic})
    return out


def parse_xmas_dpb_style(text, warn=None):
    """Zápis podľa tabuľky dpb.sk: '24.12.2026 - E: 4/14, :snowflake: historická, T: 32/4, A: 93/7' (každý deň
    zvlášť; E = električky, T = trolejbusy, A = autobusy; historická električka ide do stĺpca 215, ostatné do 7402,
    trolejbus do 6833, autobus do 4927). Chýbajúci typ (E/T/A) sa nemení. Ten istý dátum dvakrát s tými istými
    typmi sa považuje za preklep a druhý záznam sa zapíše na nasledujúci deň."""
    warn = [] if warn is None else warn
    parts = XMAS_DATE_RE.split(text or "")
    keys = [tuple(int(v) for v in parse_manual_date(d.replace(" ", "")).split(".")[::-1]) for d in parts[1::2]]
    days = {}
    for key, body in zip(keys, parts[2::2]):
        segs = XMAS_TYPE_RE.split(body)
        if len(segs) < 3:
            raise ValueError(f"Deň {key[2]}.{key[1]}.{key[0]} nemá žiadne E:/T:/A: (E = električky, T = trolejbusy, A = autobusy).")
        found = {}
        for kind, seg in zip(segs[1::2], segs[2::2]):
            found[kind.upper()] = parse_xmas_segment(seg)
        assigned = xmas_assign(found.get("E", []), found.get("T", []), found.get("A", []))
        cols = {}
        if "E" in found:
            cols["215"], cols["7402"] = assigned["215"], assigned["7402"]
        if "T" in found:
            cols["6833"] = assigned["6833"]
        if "A" in found:
            cols["4927"] = assigned["4927"]
        if key in days and any(c in days[key] for c in cols):
            nxt = datetime(*key).date().toordinal() + 1
            nxt = datetime.fromordinal(nxt)
            nkey = (nxt.year, nxt.month, nxt.day)
            if nkey in keys or nkey in days:
                raise ValueError(f"Dátum {key[2]}.{key[1]}.{key[0]} je v zadaní dvakrát.")
            warn.append(f"Dátum {key[2]}.{key[1]}.{key[0]} bol v zadaní dvakrát, druhý záznam som zapísal na "
                        f"{nkey[2]}.{nkey[1]}.{nkey[0]}.")
            key = nkey
        days.setdefault(key, {}).update(cols)
    return days


def parse_xmas_manual(text, warn=None):
    """Ručne pridané dni vianočnej výpravy. Tvar: '7.12.2026 4927 1/1 215 2/1 + 8.12.2026 6833 91/3 215 -'
    (dni oddelené +; za dátumom EVČ a k nemu linka/poradie, viac behov vozidla za sebou; '-' = v ten deň nejazdí;
    'ZV-A/' = linka bez poradia). Alebo zápis podľa dpb.sk s E:/T:/A: (parse_xmas_dpb_style). Vráti {(rok, mesiac, deň): {evc: [záznamy]}}; chyba -> ValueError."""
    if XMAS_TYPE_RE.search(text or ""):
        return parse_xmas_dpb_style(text, warn)
    days = {}
    for chunk in re.split(r"\+", text or ""):
        tokens = chunk.split()
        if not tokens:
            continue
        date = parse_manual_date(tokens[0])
        key = tuple(int(v) for v in date.split(".")[::-1])
        cols = days.setdefault(key, {})
        evc = None
        for tok in tokens[1:]:
            if "/" in tok and evc:
                line, order = parse_manual_run(tok)
                cols[evc].append({"line": line, "order": order, "prefix": "", "morning": False, "historic": False})
            elif tok == "-" and evc:
                continue
            elif "/" not in tok and tok != "-":
                evc = tok.lstrip("#")
                if evc not in XMAS_COLUMNS:
                    raise ValueError(f"EVČ '{evc}' nie je v tabuľke (sú tam {', '.join(XMAS_COLUMNS)}).")
                cols[evc] = []
            else:
                raise ValueError(f"'{tok}' v dni {date} nerozumiem: pred behom linka/poradie má byť EVČ vozidla.")
    return days


def merge_xmas(rows, manual):
    """Do riadkov z dpb.sk doplní/prepíše ručne zadané dni: vozidlo zadané ručne berie ručný údaj, ostatné
    ostávajú z dpb.sk, a čo nie je nikde, ostáva prázdne (v tabuľke preškrtnuté = nejazdí). Zoradené podľa dátumu."""
    by_day = {}
    for row in rows:
        key = tuple(int(v) for v in row["date"].split(".")[:3][::-1])
        by_day[key] = row
    for key, cols in manual.items():
        row = by_day.get(key) or {"date": f"{key[2]}.{key[1]}.{key[0]}", **{evc: [] for evc in XMAS_COLUMNS}}
        by_day[key] = dict(row, **cols)
    return [by_day[k] for k in sorted(by_day)]


async def send_xmas(session, db, notify, manual=False, extra=None):
    """Vianočná výprava z dpb.sk; `extra` (env XMAS_MANUAL) = ručne pridané/prepísané dni, pozri parse_xmas_manual."""
    extra = os.getenv("XMAS_MANUAL", "") if extra is None else extra
    warns = []
    try:
        extra_days = parse_xmas_manual(extra, warns)
    except ValueError as e:
        await notify(IMHD_CHANNEL_ID, "⚠️ Ručné dni vianočnej výpravy", f"{e}\nNič sa neposlalo, oprav zadanie.", None)
        return
    if not XMAS_DPB_ENABLED:   # dpb.sk/vianoce sa nečíta, len ručne zadané dni
        rows, problems = [], []
        if not extra_days:
            await notify(IMHD_CHANNEL_ID, "Vianočná výprava", "Čítanie dpb.sk/vianoce je **vypnuté**. "
                         "Zadaj dni ručne v poli `xmas_manual`, napr. `24.12.2026 215 ❄/1 7402 4/2 6833 32/1 4927 93/1`.", None)
            return
    else:
        if not manual:
            meta_set(db, "xmas_try", str(time.time()))
        renderer = PageRenderer()
        try:
            rows, problems = await scrape_xmas(renderer)
        except Exception as e:
            log.exception("Vianočná výprava zlyhala")
            rows, problems = [], [f"chyba pri čítaní stránky: {type(e).__name__}"]
        finally:
            await renderer.close()
    today = local_now().strftime("%Y-%m-%d")
    problems = list(problems) + warns
    if extra_days:
        rows = merge_xmas(rows, extra_days)
    if rows:
        cache = {}
        lines = sorted({e["line"] for row in rows for evc in XMAS_COLUMNS for e in row[evc]})
        images = {line: await fetch_line_image(session, XMAS_IMAGE_LINE.get(line, line), cache) for line in lines}
        note = ("⚠️ " + "\n⚠️ ".join(problems[:10])) if problems else ""
        parts = [rows[i:i + XMAS_MAX_DAYS] for i in range(0, len(rows), XMAS_MAX_DAYS)]   # tabuľka má byť čitateľná
        for n, part in enumerate(parts, start=1):
            await notify(IMHD_CHANNEL_ID, "Vianočná výprava" + (f" ({n}/{len(parts)})" if len(parts) > 1 else ""),
                         note if n == 1 else "", XMAS_URL, render_xmas(part, images))
        if not manual:
            meta_set(db, "xmas_date", today)
    elif manual or meta_get(db, "xmas_warned") != today:  # pri automatike varuj raz denne, skúša sa ďalej
        meta_set(db, "xmas_warned", today)
        await notify(IMHD_CHANNEL_ID, "⚠️ Vianočnú výpravu sa nepodarilo prečítať", "\n".join(problems), XMAS_URL)
    db.commit()


# ----------------------------------------------------------------------------- špeciálne vozy (speci.txt)
SPECI_RE = re.compile(r"^(?P<typ>.+?)\s+[-–—]\s+(?P<evc>\S+)\s+[-–—]\s+(?P<id>\d+)"
                      r"(?:\s+[-–—]\s+(?P<image>https?://\S+))?\s*$")


def load_speci():
    """Riadky 'DPMB #38 - 38 - 217' (Typ - EVČ - ID) a voliteľne '... - 217 - https://odkaz-na-obrazok'.
    Riadok začínajúci '#' je poznámka. Vráti [{typ, evc, id, image}]."""
    out = []
    if os.path.exists(SPECI_FILE):
        for line in open(SPECI_FILE, encoding="utf-8-sig"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = SPECI_RE.match(line)
            if m:
                out.append({"typ": m["typ"].strip(), "evc": m["evc"], "id": int(m["id"]), "image": m["image"] or ""})
            else:
                log.warning("speci: nerozumiem riadku %r (čakám 'Typ - EVČ - ID')", line)
    return out


def speci_due(db, now=None):
    now = now or local_now()
    return SPECI_FROM <= now.strftime("%H:%M") < SPECI_TO and meta_get(db, "speci_date") != now.strftime("%Y-%m-%d")


def find_type_link(page_html, base_url):
    """Odkaz na typ vozidla z hlavičky stránky vozidla ('Vozidlá › Električky › DPMB #38 › #38')."""
    soup = BeautifulSoup(page_html, "html.parser")
    scopes = ([soup.find("h1")] if soup.find("h1") else []) + [soup]
    for scope in scopes:
        for a in scope.find_all("a", href=True):
            if "popis-typu-vozidla" in a["href"]:
                return urljoin(base_url, a["href"])
    return None


def find_schematic_url(page_html, base_url):
    """Výkres vozidla na stránke typu (obrázok pod nadpisom, adresa /media/vs/...); inak aspoň og:image."""
    soup = BeautifulSoup(page_html, "html.parser")
    for img in soup.find_all("img"):
        for attr in ("src", "data-src", "data-original"):
            src = img.get(attr) or ""
            if "/media/vs/" in src:
                return urljoin(base_url, src)
    og = soup.find("meta", attrs={"property": "og:image"})
    return urljoin(base_url, og["content"]) if og and og.get("content") else None


def render_speci(vehicle_png, evc, runs):
    """Karta špeciálneho vozu: hore výkres vozidla, pod ním '#EVČ jazdí [linka]/poradie'.
    runs = [(png linky | None, linka, poradie)]. Vráti PNG."""
    from PIL import Image, ImageDraw
    width, pad, line_h, badge_h = 1400, 44, 160, 130
    font = load_font(118)

    def open_rgba(source):
        im = Image.open(source).convert("RGBA")
        return im.crop(im.getchannel("A").getbbox() or (0, 0) + im.size)

    drawing = None
    if vehicle_png:
        try:
            im = Image.open(io.BytesIO(vehicle_png)).convert("RGBA")
            flat = Image.new("RGBA", im.size, (255, 255, 255, 255))
            flat.alpha_composite(im)
            scale = min((width - 2 * pad - 40) / im.width, 820 / im.height, 2.0)
            drawing = flat.convert("RGB").resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))),
                                                 Image.LANCZOS)
        except Exception:
            log.exception("Obrázok špeciálneho vozu sa nedá načítať")

    items, x, row = [], pad, 0            # (druh, riadok, x, údaj)
    label = f"#{evc} jazdí"
    items.append(("text", 0, x, label))
    x += int(font.getlength(label)) + 34
    for n, (png, line, order) in enumerate(runs[:6]):
        badge = None
        if png:
            badge = open_rgba(io.BytesIO(png))
            badge = badge.resize((max(1, round(badge.width * badge_h / badge.height)), badge_h), Image.LANCZOS)
        text = run_label(line, order, badge)
        item_w = (badge.width + 12 if badge else 0) + font.getlength(text)
        if n:
            items.append(("text", row, x, ","))
            x += int(font.getlength(",")) + 26
            if x + item_w > width - pad:
                row, x = row + 1, pad
        items.append(("run", row, x, (badge, text)))
        x += int(item_w)

    panel_h = drawing.height + 48 if drawing else 0
    top = pad // 2
    cap_top = top + panel_h + (28 if drawing else 0)
    height = cap_top + (row + 1) * line_h + pad // 2
    img = Image.new("RGB", (width, height), (30, 31, 34))
    draw = ImageDraw.Draw(img)
    if drawing:
        draw.rounded_rectangle((pad, top, width - pad, top + panel_h), radius=30, fill=(255, 255, 255))
        img.paste(drawing, ((width - drawing.width) // 2, top + 24))
    for kind, line_no, ix, data in items:
        cy = cap_top + line_no * line_h + line_h // 2
        if kind == "text":
            draw.text((ix, cy + 42), data, font=font, fill="white", anchor="ls")
        else:
            badge, text = data
            tx = ix
            if badge:
                img.paste(badge, (ix, cy - badge.height // 2), badge)
                tx = ix + badge.width + 12
            draw.text((tx, cy + 42), text, font=font, fill="white", anchor="ls")
    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()


# ----------------------------------------------------------------------------- imhd monitor
class ImhdMonitor:
    def __init__(self, session, db, notify):
        self.session, self.db, self.notify = session, db, notify
        self.pause_until = 0.0
        self.truncated = False
        self.deadline = 0
        self.baseline = meta_get(db, "imhd_baseline") != "1"
        self.stats = self.new_stats()
        self.watched = set()           # ID sledovaných vozidiel
        self.pending_missing = []
        self.line_images = {}
        self.first_database = False
        self.changed = []
        self.new_runs = {}
        self.problems = {}             # ID sledovaného vozidla -> prečo sa nepodarilo skontrolovať
        self.nad_sent = 0
        self.watch_evc = {}            # ID sledovaného vozidla -> EVČ z watch_evc.txt (určuje vzhľad)

    @staticmethod
    def new_stats():
        return {"checked": 0, "changes": 0, "errors": 0, "vehicles": 0, "unparsed": 0}

    async def send_run(self, vid, data, record, heading="Nové vypravenie"):
        """record = '3.12.2026 91/1' -> obrázok linky 91 a poradie 1."""
        date, run = record.split(" ", 1)
        line, order = run.split("/", 1)
        badge = await fetch_line_image(self.session, line, self.line_images)
        style = CARD_STYLES.get(self.watch_evc.get(vid) or evc_of(data))
        text, image = run_card(badge, date, line, order, style, heading)
        await self.notify(IMHD_CHANNEL_ID, f"EVČ {label_of(evc_of(data), data['specs'].get('Typ'))}",
                          text, IMHD_URL.format(id=vid), image)

    async def fetch(self, vid):
        return await self.fetch_url(IMHD_URL.format(id=vid))

    async def fetch_url(self, url):
        if not IMHD_ENABLED:   # tvrdá poistka: nič sa nesťahuje z imhd.sk
            log.info("imhd.sk je VYPNUTÉ (IMHD_ENABLED), nesťahujem %s", url)
            return "disabled", None
        for attempt in range(4):
            wait = self.pause_until - time.time()
            if wait > 0:
                await asyncio.sleep(wait)
            try:
                async with self.session.get(url) as r:
                    if r.status == 200:
                        return "ok", await r.text()
                    if r.status in (404, 410):
                        return "missing", None
                    if r.status == 429 or r.status >= 500:
                        ra = r.headers.get("Retry-After")
                        delay = int(ra) if ra and ra.isdigit() else 30 * (attempt + 1)
                        self.pause_until = time.time() + delay
                        log.warning("HTTP %s pre %s, pauza %ss", r.status, url, delay)
                        continue
                    log.warning("HTTP %s pre %s", r.status, url)
                    return "error", None
            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                log.warning("Chyba %s: %r", url, e)
                await asyncio.sleep(2 * (attempt + 1))
        return "error", None

    async def check_one(self, vid):
        status, page = await self.fetch(vid)
        if status == "error":
            self.stats["errors"] += 1
            if vid in self.watched:
                self.problems[vid] = "chyba sťahovania stránky"
            self.error_streak += 1
            if self.error_streak >= IMHD_MAX_ERRORS:
                self.blocked = True
            self.db.execute("UPDATE vehicles SET checked=? WHERE id=?", (time.time(), vid))
            return
        self.error_streak = 0
        new = parse_vehicle(page) if status == "ok" else None
        if new:
            self.stats["vehicles"] += 1
        row = self.db.execute("SELECT state, missing FROM vehicles WHERE id=?", (vid,)).fetchone()
        now = time.time()

        if new is None and status == "ok" and row and row[0]:
            # známe vozidlo, ale stránku sa nepodarilo prečítať - starý stav nechaj tak
            self.stats["unparsed"] += 1
            if vid in self.watched:
                self.problems[vid] = "stránku sa nepodarilo prečítať"
            self.db.execute("UPDATE vehicles SET checked=? WHERE id=?", (time.time(), vid))
            return

        if new is None:  # neexistuje
            if status == "ok" and row is None:
                self.pending_missing.append(vid)  # zapíše sa, len ak parser v tomto prechode funguje
                return
            if row is None:
                self.db.execute("INSERT INTO vehicles(id,state,missing,checked) VALUES(?,?,1,?)", (vid, None, now))
            elif row[1] == 0:
                self.db.execute("UPDATE vehicles SET missing=1, checked=? WHERE id=?", (now, vid))
            else:
                self.db.execute("UPDATE vehicles SET checked=? WHERE id=?", (now, vid))
            return

        old = json.loads(row[0]) if row and row[0] else None
        # prvá databáza sa len vytvára - s ničím sa neporovnáva
        changes = [] if self.baseline or old is None else diff_vehicle(old, new)

        runs = []
        if old is not None and vid in self.watched:
            # aj druhá služba v ten istý deň; staré dni (spätné dopisy) sa neohlasujú
            runs = new_runs_since(old.get("dispatch", []), new["dispatch"])

        if old != new or row is None or row[1] == 1:
            self.db.execute(
                "INSERT INTO vehicles(id,state,missing,checked) VALUES(?,?,0,?) "
                "ON CONFLICT(id) DO UPDATE SET state=excluded.state, missing=0, checked=excluded.checked",
                (vid, json.dumps(new, ensure_ascii=False), now))
        else:
            self.db.execute("UPDATE vehicles SET checked=? WHERE id=?", (now, vid))

        if changes and not self.baseline:
            self.stats["changes"] += 1
            self.changed.append((vid, evc_of(new)))
            url = IMHD_URL.format(id=vid)
            await self.notify(IMHD_CHANNEL_ID, f"Zmena: EVČ {evc_of(new)} – {new['title']} (ID {vid})",
                              f"🔗 {url}\n\n" + "\n\n".join(changes), url)
        if runs and not self.baseline:
            self.new_runs[vid] = len(runs)
            for record in reversed(runs):  # od najstaršieho
                await self.send_run(vid, new, record)

    async def download_image(self, url):
        if not IMHD_ENABLED:   # tvrdá poistka: ani obrázky z imhd.sk
            return None
        try:
            async with self.session.get(url) as r:
                ctype = r.content_type or ""
                if r.status == 200 and not ctype.startswith("text/") and "svg" not in ctype:
                    return await r.read()
                log.warning("Obrázok %s: HTTP %s %s", url, r.status, ctype)
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            log.warning("Obrázok %s: %r", url, e)
        return None

    async def speci_image(self, v, page):
        """Obrázok vozidla: odkaz zo speci.txt, inak výkres zo stránky typu (odkaz v hlavičke vozidla)."""
        if v["image"]:
            data = await self.download_image(v["image"])
            if data:
                return data
            log.warning("speci %s: obrázok zo speci.txt sa nepodarilo stiahnuť, skúšam stránku typu", v["evc"])
        page_url = IMHD_URL.format(id=v["id"])
        type_url = find_type_link(page, page_url)
        if not type_url:
            log.warning("speci %s: v hlavičke stránky som nenašiel odkaz na typ vozidla", v["evc"])
            return None
        status, type_page = await self.fetch_url(type_url)
        if status != "ok":
            log.warning("speci %s: stránku typu %s sa nepodarilo stiahnuť", v["evc"], type_url)
            return None
        img_url = find_schematic_url(type_page, type_url)
        if not img_url:
            log.warning("speci %s: na stránke typu %s som nenašiel obrázok", v["evc"], type_url)
            return None
        return await self.download_image(img_url)

    async def send_speci(self, v, runs, page, test=False):
        vehicle_png = await self.speci_image(v, page)
        items = []
        for record in runs[:6]:
            date, run = record.split(" ", 1)
            line, order = run.split("/", 1)
            items.append((await fetch_line_image(self.session, line, self.line_images), line, order, date))
        image = None
        try:
            image = render_speci(vehicle_png, v["evc"], [(b, l, o) for b, l, o, _ in items])
        except Exception:
            log.exception("Karta špeciálneho vozu sa nepodarila")
        image = image or vehicle_png
        desc = "\n".join(f"#{v['evc']} jazdí **{l}/{o}** ({d})" for _, l, o, d in items)
        url = IMHD_URL.format(id=v["id"])
        if test:
            content, ping = "🧪 TEST: ŠPECIÁLNY VOZ JE VONKU 🤤🤤🤤", None
        else:
            content, ping = f"<@{SPECI_PING_ID}>\n# ŠPECIÁLNY VOZ JE VONKU 🤤🤤🤤", SPECI_PING_ID
        await self.notify(IMHD_CHANNEL_ID, f"{v['typ']} (#{v['evc']})", desc, url, image,
                          content=content, ping=ping)

    async def check_speci(self, test=False, only=""):
        """Skontroluje vozy zo speci.txt. Ozve sa len pri novom zázname o vypravení (prvá kontrola voza
        iba uloží stav). Po automatickej kontrole príde ešte súhrn výsledku (aj keď sa nič nezmenilo).
        test=True: pošle posledné vypravenie každého voza, aj keď nie je nové, bez pingu a bez súhrnu."""
        if not IMHD_ENABLED:
            log.info("speci: imhd.sk je VYPNUTÉ (IMHD_ENABLED), preskakujem")
            return 0
        vehicles = load_speci()
        if only:
            vehicles = [v for v in vehicles if only in (v["evc"], str(v["id"]))]
        if not vehicles:
            log.info("speci: žiadne vozy na kontrolu (%s)", SPECI_FILE)
            return 0
        seen = json.loads(meta_get(self.db, SPECI_SEEN_KEY) or "{}")
        sent, lines = 0, []
        for v in vehicles:
            key = str(v["id"])
            name = f"#{v['evc']} ({v['typ']})"
            status, page = await self.fetch_url(IMHD_URL.format(id=v["id"]))
            data = parse_vehicle(page) if status == "ok" else None
            if not data:
                log.warning("speci %s (ID %s): stránku sa nepodarilo prečítať (%s)", v["evc"], v["id"], status)
                lines.append(f"{name}: ⚠️ stránku sa nepodarilo prečítať")
                if test:
                    await self.notify(IMHD_CHANNEL_ID, f"⚠️ Špeciálny voz #{v['evc']}",
                                      f"Stránku vozidla s ID {v['id']} sa nepodarilo prečítať.",
                                      IMHD_URL.format(id=v["id"]))
                await asyncio.sleep(IMHD_DELAY)
                continue
            current = data.get("dispatch", [])
            last = "; ".join(newest_runs(current)) or "žiadny záznam o vypravení"
            runs = []
            if test:
                runs = newest_runs(current)
                if not runs:
                    await self.notify(IMHD_CHANNEL_ID, f"{v['typ']} (#{v['evc']})", "Žiadny záznam o vypravení.",
                                      IMHD_URL.format(id=v["id"]))
                    continue
            elif key not in seen:
                lines.append(f"{name}: prvá kontrola, stav uložený (posledné: {last})")
                seen[key] = current            # prvá kontrola: dnešný stav sa len zapamätá
                meta_set(self.db, SPECI_SEEN_KEY, json.dumps(seen, ensure_ascii=False))
                continue
            else:
                runs = new_runs_since(seen[key], current)
            if runs:
                await self.send_speci(v, runs, page, test=test)
                sent += 1
            lines.append(f"{name}: " + (f"🤤 NOVÉ záznamy: {len(runs)} ({'; '.join(runs[:3])})" if runs
                                        else f"bez zmeny (posledné: {last})"))
            if not test:
                seen[key] = current
                meta_set(self.db, SPECI_SEEN_KEY, json.dumps(seen, ensure_ascii=False))
            await asyncio.sleep(IMHD_DELAY)
        if not test:
            title = (f"🤤 Kontrola špeciálnych vozov hotová: nové vypravenia u {sent} voz(ov)" if sent
                     else "✅ Kontrola špeciálnych vozov hotová: nič nové")
            await self.notify(IMHD_CHANNEL_ID, title, "\n".join(lines))
        return sent

    async def send_nad(self, rec):
        line, order = rec["line"], rec["order"]
        badge = await fetch_line_image(self.session, line, self.line_images)
        image = (compose_badge_image(badge, left="NAD") if badge else None) or badge
        text = nad_text(line, order, rec["vehicle"], rec["date"], rec["atypical"])
        await self.notify(IMHD_CHANNEL_ID, f"NAD {line}", text, NAD_URL.format(line=line.lower()), image)

    async def check_nad(self):
        """Pozrie výpravu liniek X1/X3/X4/X9. Dnešné záznamy, ktoré ešte neboli hlásené, vypíše všetky."""
        if not IMHD_ENABLED:
            log.info("NAD: imhd.sk je VYPNUTÉ (IMHD_ENABLED), preskakujem")
            return
        today = today_str()
        state = json.loads(meta_get(self.db, "nad_posted") or "{}")
        if state.get("date") != today:  # nový deň -> zoznam už hlásených sa začína odznova
            state = {"date": today, "keys": []}
        posted = set(state["keys"])
        renderer = PageRenderer()
        try:
            await self.check_nad_lines(today, state, posted, renderer)
        finally:
            await renderer.close()

    async def check_nad_lines(self, today, state, posted, renderer):
        fetched = no_table = 0
        for line in NAD_LINES:
            url = NAD_URL.format(line=line.lower())
            status, page = await self.fetch_url(url)
            if status != "ok":
                log.warning("NAD %s: stránku sa nepodarilo stiahnuť (%s)", line, status)
                continue
            fetched += 1
            records, has_table = parse_line_search(page, line)
            if not has_table:  # tabuľku dopĺňa JavaScript -> vykresliť v prehliadači
                rendered = await renderer.get(url)
                if rendered:
                    records, has_table = parse_line_search(rendered, line)
            no_table += not has_table
            for rec in sorted((r for r in records if day_key(r["date"]) == day_key(today)),
                              key=lambda r: r["order"]):
                key = f"{rec['line']}/{rec['order']}/{rec['vehicle']}"
                if key in posted:
                    continue
                await self.send_nad(rec)
                posted.add(key)
                self.nad_sent += 1
                state["keys"] = sorted(posted)
                meta_set(self.db, "nad_posted", json.dumps(state, ensure_ascii=False))
            await asyncio.sleep(IMHD_DELAY)
        if fetched and no_table == fetched and meta_get(self.db, "nad_warned") != today:
            meta_set(self.db, "nad_warned", today)  # upozornenie najviac raz za deň
            await self.notify(IMHD_CHANNEL_ID, "⚠️ NAD kontrola nevidí tabuľku",
                              "Na stránkach výprav liniek " + ", ".join(NAD_LINES) + " som nenašiel tabuľku s výsledkami, "
                              "ani po vykreslení v prehliadači. Skontroluj, či je nainštalovaný `playwright` "
                              "(requirements.txt) a Chrome, a pozri log behu (hľadaj `Prehliadač`/`Playwright`).",
                              NAD_URL.format(line=NAD_LINES[0].lower()))

    async def worker(self, q):
        while True:
            if self.blocked:
                return
            if self.deadline and time.time() > self.deadline:
                self.truncated = True
                return
            try:
                vid = q.get_nowait()
            except asyncio.QueueEmpty:
                return
            try:
                await self.check_one(vid)
            except Exception:
                log.exception("check_one(%s) zlyhalo", vid)
                self.stats["errors"] += 1
            self.stats["checked"] += 1
            if self.stats["checked"] % 250 == 0:
                self.db.commit()
                log.info("imhd: %s ID skontrolovaných (zmeny %s, chyby %s)",
                         self.stats["checked"], self.stats["changes"], self.stats["errors"])
            await asyncio.sleep(IMHD_DELAY)

    def plan_ids(self):
        """Ktoré ID sa teraz skontrolujú: sledované vždy, z ostatných len najstaršia časť."""
        rows = {r[0]: (r[1], r[2]) for r in self.db.execute("SELECT id, missing, checked FROM vehicles")}
        all_ids = range(IMHD_MIN_ID, IMHD_MAX_ID + 1)

        def oldest(group, cycle_h=None):
            group = sorted((i for i in group if i not in self.watched),
                           key=lambda i: (rows[i][1] if i in rows else 0, i))
            if cycle_h is None:
                return group
            return group[:math.ceil(len(group) * min(1, IMHD_INTERVAL_H / cycle_h))]

        existing = [i for i in all_ids if i in rows and not rows[i][0]]
        if self.baseline:  # prvá databáza: len ešte nenačítané ID (+ jedno známe vozidlo na kontrolu parsera)
            rest = oldest(i for i in all_ids if i not in rows) + oldest(existing)[:1]
        else:
            rest = oldest(existing, IMHD_FULL_CYCLE_H)
            rest += oldest((i for i in all_ids if i not in rows or rows[i][0]), IMHD_MISSING_CYCLE_H)
        return sorted(self.watched) + rest

    async def run_cycle(self):
        self.stats = self.new_stats()
        self.pending_missing = []
        self.truncated = False
        self.changed, self.new_runs, self.problems = [], {}, {}
        self.map_watch_evc()
        self.watched ={vid for _, hits, _ in resolve_watched(self.db) for vid, _ in hits}
        wanted = {i for _, _, i in load_watched_evc() if i}
        self.watched |= wanted
        self.deadline = time.time() + IMHD_MAX_MINUTES * 60 if IMHD_MAX_MINUTES else 0
        self.error_streak, self.blocked = 0, False
        ids = self.plan_ids()
        q = asyncio.Queue()
        for i in ids:
            q.put_nowait(i)
        await asyncio.gather(*[self.worker(q) for _ in range(IMHD_CONCURRENCY)])
        if self.stats["vehicles"]:
            now = time.time()
            self.db.executemany("INSERT OR IGNORE INTO vehicles(id,state,missing,checked) VALUES(?,NULL,1,?)",
                                [(i, now) for i in self.pending_missing])
        self.db.commit()

    def map_watch_evc(self):
        self.watch_evc = {i: evc for evc, _, i in load_watched_evc() if i}
        for (evc, _, _), hits, _ in resolve_watched(self.db):
            self.watch_evc.update({vid: evc for vid, _ in hits})

    async def refresh_watched(self):
        """Skontroluje len sledované vozidlá (keď treba zhrnutie mimo veľkej kontroly)."""
        if not IMHD_ENABLED:
            log.info("imhd.sk je VYPNUTÉ (IMHD_ENABLED), preskakujem kontrolu sledovaných vozidiel")
            return
        self.map_watch_evc()
        self.watched = set(self.watch_evc)
        self.problems, self.new_runs, self.changed, self.pending_missing = {}, {}, [], []
        self.error_streak, self.blocked = 0, False
        for vid in sorted(self.watched):
            if self.blocked:
                self.problems[vid] = "imhd.sk neodpovedá"
                continue
            try:
                await self.check_one(vid)
            except Exception:
                log.exception("check_one(%s) zlyhalo", vid)
                self.problems[vid] = "chyba kontroly"
            await asyncio.sleep(IMHD_DELAY)
        self.db.commit()

    async def send_summary(self, mark=True):
        """Dnešná výprava všetkých vozidiel z watch_evc (v poradí zo súboru). Kým je imhd.sk vypnuté, berie sa
        z ručne zadaných vypravení (manual_runs.json); po zapnutí imhd.sk zasa z neho."""
        today = today_str()
        rows = await (self.imhd_summary_rows(today) if IMHD_ENABLED else self.manual_summary_rows(today))
        if not rows:
            return
        await self.notify(IMHD_CHANNEL_ID, "Zhrnutie dňa", "", None, render_summary(today, rows))
        if mark:
            meta_set(self.db, "summary_date", today)

    async def manual_summary_rows(self, today):
        """Riadky zhrnutia z ručne zadaných vypravení za dnešok. Každé sledované EVČ z watch_evc má svoj riadok
        (bez záznamu = 'vozidlo dnes nejazdilo'); ručne zadané vozidlo, ktoré vo watch_evc nie je, sa pridá na koniec."""
        hidden = {evc for evc, _, _ in load_watched_evc()} - {evc for evc, _, _ in load_watched_evc(True)}   # [bez zhrnutia]
        entries = [e for e in load_manual_runs() if day_key(f"{e['date']} -") == day_key(today) and e["evc"] not in hidden]
        slots = [{"evc": evc, "typ": typ, "entries": []} for evc, typ, _ in load_watched_evc(True)]
        extra = []
        for e in entries:
            same = [s for s in slots if s["evc"] == e["evc"]]
            if len(same) > 1:   # rovnaké EVČ vo viacerých riadkoch: pomôže typ
                same = [s for s in same if s["typ"] and norm_type(s["typ"]) == norm_type(e.get("typ"))] or same
            if same:
                same[0]["entries"].append(e)
                continue
            slot = next((s for s in extra if s["evc"] == e["evc"]), None)
            if slot is None:
                slot = {"evc": e["evc"], "typ": e.get("typ", ""), "entries": []}
                extra.append(slot)
            slot["entries"].append(e)
        rows = []
        for slot in slots + extra:
            runs = []
            for e in slot["entries"]:   # '90+(192)': v dennej výprave len hlavná linka (90)
                main = PAIR_LINE_RE.fullmatch(e["line"])[1] if PAIR_LINE_RE.fullmatch(e["line"]) else e["line"]
                runs.append((await fetch_line_image(self.session, main, self.line_images), main, e["order"]))
            rows.append({"evc": slot["evc"], "runs": runs, "bow": slot["evc"] in CARD_STYLES,
                         "note": "vozidlo dnes nejazdilo"})
        return rows

    async def imhd_summary_rows(self, today):
        rows = []
        for (evc, _, wanted), hits, _ in resolve_watched(self.db, True):
            if not hits:
                rows.append({"evc": evc, "runs": [], "bow": False, "note": "vozidlo som nenašiel"})
            for vid, data in hits:
                runs = []
                for rec in data.get("dispatch", []):
                    if day_key(rec) != day_key(today):
                        continue
                    line, order = rec.split(" ", 1)[1].split("/", 1)
                    runs.append((await fetch_line_image(self.session, line, self.line_images), line, order))
                note = "nepodarilo sa overiť" if vid in self.problems else "vozidlo dnes nejazdilo"
                rows.append({"evc": evc, "runs": runs, "bow": evc in CARD_STYLES, "note": note})
        return rows

    async def announce_watched(self):
        """Potvrdí novo pridané riadky z watch_evc (bez technických údajov)."""
        self.map_watch_evc()
        done = json.loads(meta_get(self.db, "watch_announced") or "{}")
        keep = {}
        for (evc, typ, wanted), hits, same in resolve_watched(self.db):
            key = label_of(evc, typ, wanted)
            before = done.get(key)
            if not hits:
                keep[key] = before or []
                if self.baseline:
                    continue
                if wanted:
                    problem = f"Stránku vozidla s ID {wanted} sa nepodarilo prečítať: {IMHD_URL.format(id=wanted)}"
                elif same:
                    options = "\n".join(f"`{label_of(evc, d['specs'].get('Typ'))}` – {IMHD_URL.format(id=v)}"
                                        for v, d in same)
                    problem = f"Uprav riadok vo watch_evc.txt na jeden z týchto (alebo pridaj `- ID`):\n{options}"
                else:
                    problem = "Vozidlo s týmto evidenčným číslom som v databáze nenašiel. Pridaj ID, napr. `215 (T2) - 165`."
                marker = "?" + problem
                if before != [marker]:
                    await self.notify(IMHD_CHANNEL_ID, f"❓ EVČ {key}", problem)
                keep[key] = [marker]
                continue
            for vid, data in hits:
                if vid not in (before or []):
                    url = IMHD_URL.format(id=vid)
                    await self.notify(IMHD_CHANNEL_ID, f"👁 Sledujem EVČ {label_of(evc, data['specs'].get('Typ'))}",
                                      f"🔗 {url}" + ("" if data.get("dispatch") else "\nZáznam o vyprave som nenašiel."), url)
                    if data.get("dispatch") and not self.first_database:
                        for record in newest_runs(data["dispatch"]):
                            await self.send_run(vid, data, record, "Posledné vypravenie")
            keep[key] = [vid for vid, _ in hits]
        meta_set(self.db, "watch_announced", json.dumps(keep, ensure_ascii=False))

    async def check_all(self):
        """Jeden prechod + hlásenie o výsledku."""
        if not IMHD_ENABLED:   # bez hlásenia do Discordu, aby sa nehlásila falošná chyba
            log.info("imhd.sk je VYPNUTÉ (IMHD_ENABLED), kontrola vozidiel a NAD sa nespúšťa")
            return
        t0 = time.time()
        self.first_database = self.baseline
        self.nad_sent = 0
        try:  # NAD ide ako prvé, nech sa vždy stihne a jej chyba nezastaví kontrolu vozidiel
            await self.check_nad()
        except Exception:
            log.exception("NAD kontrola zlyhala")
        await self.run_cycle()
        s = self.stats
        took = (time.time() - t0) / 60
        total = self.db.execute("SELECT COUNT(*) FROM vehicles WHERE missing=0").fetchone()[0]
        info = (f"Skontrolované ID: {s['checked']} za {took:.1f} min\nVozidiel v databáze: {total}\n"
                f"Chyby sťahovania: {s['errors']}, neprečítané stránky: {s['unparsed']}")
        if NAD_LINES:
            info += f"\nNAD ({', '.join(NAD_LINES)}): nové hlásenia: {self.nad_sent}"
        if self.blocked:
            title = "⛔ Kontrola zastavená: imhd.sk opakovane neodpovedá, skúsim nabudúce"
        elif s["checked"] and not s["vehicles"]:
            title = "❌ Kontrola zlyhala: neprečítal som ani jedno vozidlo"
        elif self.baseline:
            done = self.db.execute("SELECT COUNT(*) FROM vehicles WHERE id BETWEEN ? AND ?",
                                   (IMHD_MIN_ID, IMHD_MAX_ID)).fetchone()[0]
            if not self.truncated or done >= IMHD_MAX_ID - IMHD_MIN_ID + 1:
                self.baseline = False
                meta_set(self.db, "imhd_baseline", "1")
                title = "✅ Prvá databáza vytvorená, od ďalšej kontroly hlásim zmeny"
            else:
                title = "⏳ Prvá databáza ešte nie je celá, pokračujem nabudúce"
        elif s["changes"] or self.new_runs:
            title = (f"✅ Kontrola hotová: zmenené vozidlá: {s['changes']}, "
                     f"nové vypravenia: {sum(self.new_runs.values())}")
        else:
            title = "✅ Kontrola hotová: nič sa nezmenilo"
        if self.truncated:
            info += "\n⚠️ Časový limit: zvyšné ID prídu na rad ako prvé nabudúce."
        if self.changed:
            info += "\n\n**Zmenené popisy:**\n" + "\n".join(
                f"EVČ {evc}: {IMHD_URL.format(id=vid)}" for vid, evc in self.changed[:30])
            if len(self.changed) > 30:
                info += f"\n… a ďalších {len(self.changed) - 30}"
        watched = [(label_of(*k), vid, data) for k, hits, _ in resolve_watched(self.db) for vid, data in hits]
        if watched and not self.first_database:
            lines = []
            for name, vid, data in watched:  # každé sledované vozidlo má v súhrne svoj riadok
                last = "; ".join(newest_runs(data.get("dispatch", []))) or "žiadny záznam o vypravení"
                state = f"nové záznamy: {self.new_runs[vid]}" if vid in self.new_runs else "bez zmeny"
                line = f"EVČ {name}: {state} (posledné: {last})"
                if vid in self.problems:
                    line += f" ⚠️ {self.problems[vid]}"
                lines.append(line)
            info += "\n\n**Výprava sledovaných vozidiel:**\n" + "\n".join(lines)
        if not self.baseline:
            await self.announce_watched()
        await self.notify(IMHD_CHANNEL_ID, title, info)
        log.info("%s | %s", title, info.replace("\n", " | "))

    async def loop(self):
        if not IMHD_ENABLED:
            log.warning("imhd.sk je VYPNUTÉ (IMHD_ENABLED=0), imhd monitor sa nespúšťa")
            return
        while True:
            t0 = time.time()
            await self.check_all()
            await asyncio.sleep(max(0, IMHD_INTERVAL_H * 3600 - (time.time() - t0)))


# ----------------------------------------------------------------------------- blob monitor
def norm_url(u):
    return quote(unquote(htmllib.unescape(u)).rstrip(".,;"), safe="/:")


def pretty_name(url):
    return unquote(url.rsplit("/", 1)[-1])


class BlobMonitor:
    def __init__(self, session, db, notify):
        self.session, self.db, self.notify = session, db, notify
        self.baseline = meta_get(db, "blob_baseline") != "1"
        self.listing_ok = None

    async def head(self, url):
        try:
            async with self.session.head(url, allow_redirects=True) as r:
                return r.status, r.headers.get("ETag"), r.headers.get("Last-Modified"), r.headers.get("Content-Length")
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            log.warning("HEAD %s: %r", url, e)
            return None, None, None, None

    async def list_container(self):
        """Funguje len ak má kontajner povolený verejný list. Inak vráti None."""
        names, marker = [], None
        while True:
            params = {"restype": "container", "comp": "list", "maxresults": "5000"}
            if BLOB_PREFIX:
                params["prefix"] = BLOB_PREFIX
            if marker:
                params["marker"] = marker
            try:
                async with self.session.get(BLOB_BASE, params=params) as r:
                    if r.status != 200:
                        if self.listing_ok is not False:
                            log.info("Výpis kontajnera nie je verejný (HTTP %s) - používam odkazy zo stránok a watchlist", r.status)
                        self.listing_ok = False
                        return None
                    root = ET.fromstring(await r.text())
            except (aiohttp.ClientError, asyncio.TimeoutError, ET.ParseError) as e:
                log.warning("list_container: %r", e)
                return None
            self.listing_ok = True
            names += [b.findtext("Name") for b in root.iter("Blob") if b.findtext("Name")]
            marker = root.findtext("NextMarker")
            if not marker:
                return [f"{BLOB_BASE}/{quote(n)}" for n in names]

    async def scrape_pages(self):
        found = set()
        for page in BLOB_PAGES:
            try:
                async with self.session.get(page) as r:
                    if r.status == 200:
                        found.update(norm_url(u) for u in BLOB_RE.findall(await r.text()))
                    else:
                        log.warning("%s -> HTTP %s", page, r.status)
            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                log.warning("scrape %s: %r", page, e)
        return found

    def watchlist(self):
        urls = set()
        if os.path.exists(BLOB_WATCH_FILE):
            for line in open(BLOB_WATCH_FILE, encoding="utf-8"):
                line = line.strip()
                if line and not line.startswith("#"):
                    urls.add(norm_url(line))
        return urls

    def describe(self, status, lastmod, size):
        kb = f"{int(size) / 1024:.0f} kB" if size and size.isdigit() else "?"
        return f"Veľkosť: {kb}\nZmenené: {lastmod or '?'}"

    async def cycle(self):
        if not BLOB_ENABLED:   # vypnuté: žiadne požiadavky na dpba.blob.core.windows.net ani www.dpb.sk
            log.warning("Blob monitor je VYPNUTÝ (BLOB_ENABLED=0)")
            return
        candidates = set(self.watchlist())
        listed = await self.list_container()
        if listed:
            candidates.update(norm_url(u) for u in listed)
        candidates |= await self.scrape_pages()

        known = {r[0]: r for r in self.db.execute("SELECT url, etag, lastmod, size, status FROM blobs")}

        for url in sorted(candidates - set(known)):
            status, etag, lm, size = await self.head(url)
            if status is None:
                continue
            self.db.execute("INSERT OR REPLACE INTO blobs VALUES(?,?,?,?,?)", (url, etag, lm, size, status))
            if status == 200 and not self.baseline:
                await self.notify(BLOB_CHANNEL_ID, f"🆕 Nový súbor: {pretty_name(url)}", self.describe(status, lm, size), url)
            await asyncio.sleep(0.2)

        for url, (_, o_etag, o_lm, o_size, o_status) in known.items():
            status, etag, lm, size = await self.head(url)
            if status is None or status >= 500:
                continue
            title = None
            if status == 200 and o_status != 200:
                title = f"🆕 Súbor sa objavil: {pretty_name(url)}"
            elif status == 200 and (etag != o_etag or size != o_size):
                title = f"♻️ Súbor sa zmenil: {pretty_name(url)}"
            elif status != 200 and o_status == 200:
                title = f"⚠️ Súbor zmizol: {pretty_name(url)}"
            if title and not self.baseline:
                await self.notify(BLOB_CHANNEL_ID, title, self.describe(status, lm, size), url)
            if (status, etag, size) != (o_status, o_etag, o_size):
                self.db.execute("UPDATE blobs SET etag=?, lastmod=?, size=?, status=? WHERE url=?",
                                (etag, lm, size, status, url))
            await asyncio.sleep(0.2)
        self.db.commit()

    async def loop(self):
        while True:
            try:
                await self.cycle()
                if self.baseline:
                    self.baseline = False
                    meta_set(self.db, "blob_baseline", "1")
                    n = self.db.execute("SELECT COUNT(*) FROM blobs").fetchone()[0]
                    await self.notify(BLOB_CHANNEL_ID, "DPB blob monitor", f"✅ Sledujem {n} súborov. Odteraz hlásim nové a zmenené.")
            except Exception:
                log.exception("blob cycle zlyhal")
            await asyncio.sleep(BLOB_INTERVAL_MIN * 60)


# ----------------------------------------------------------------------------- discord
def make_session():
    return aiohttp.ClientSession(headers={"User-Agent": USER_AGENT}, timeout=aiohttp.ClientTimeout(total=30))


def make_webhook_notify(session):
    lock = asyncio.Lock()

    async def notify(channel_id, title, desc, url=None, image=None, content=None, ping=None, image_url=None):
        embed = {"color": 0xE67E22}
        if title:
            embed["title"] = title[:256]
        if desc:
            embed["description"] = desc[:4000]
        if url:
            embed["url"] = url
        if image_url and not image:   # obrázok z odkazu (Discord si ho načíta sám)
            embed["image"] = {"url": image_url}
        payload = {"embeds": [embed]}
        if content:  # obyčajný text nad embedom; ping funguje len tu, nie v embede
            payload["content"] = content[:2000]
            payload["allowed_mentions"] = {"users": [str(ping)]} if ping else {"parse": []}
        async with lock:  # webhook limit ~30 správ/min
            for _ in range(5):
                try:
                    if image:
                        embed["image"] = {"url": "attachment://linka.png"}
                        form = aiohttp.FormData()
                        form.add_field("payload_json", json.dumps(payload))
                        form.add_field("files[0]", image, filename="linka.png", content_type="image/png")
                        body = {"data": form}
                    else:
                        body = {"json": payload}
                    async with session.post(WEBHOOK_URL, **body) as r:
                        if r.status == 429:
                            data = await r.json(content_type=None)
                            await asyncio.sleep(float(data.get("retry_after", 5)) + 0.5)
                            continue
                        if r.status >= 300:
                            log.error("Webhook HTTP %s: %s", r.status, (await r.text())[:200])
                        break
                except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                    log.warning("Webhook chyba: %r", e)
                    await asyncio.sleep(3)
            await asyncio.sleep(2.2)

    return notify


def claim_slot(db, scheduled, now=None, key="next_due", hours=None):
    """Drží rytmus každých `hours` (predvolene IMHD_INTERVAL_H) hodín od prvého spustenia. Ručné spustenie beží vždy."""
    now = now or time.time()
    step = (hours or IMHD_INTERVAL_H) * 3600
    due = float(meta_get(db, key) or 0)
    if scheduled and due and now < due - 60:
        return False
    if not due:
        due = now
    while due - 60 <= now:
        due += step
    meta_set(db, key, str(due))
    return True


async def run_once(scheduled=False, summary_now=False, xmas_now=False, speci_now=False):
    """Jeden prechod všetkého a koniec (pre GitHub Actions / cron)."""
    if not WEBHOOK_URL:
        raise SystemExit("Nastav DISCORD_WEBHOOK_URL")
    db = open_db()
    forced = summary_now or xmas_now or speci_now   # ručne vyžiadané: pošle sa iba to
    full = False if forced else claim_slot(db, scheduled)
    speci = speci_now or (not forced and speci_due(db))
    xmas = xmas_now or (not forced and xmas_due(db))
    summary = summary_now or (not forced and summary_due(db))
    if not IMHD_ENABLED:   # imhd.sk je vypnuté: žiadne špeciálne vozy; zhrnutie ide z ručne zadaných vypravení
        speci = False
    if not (full or xmas or summary or speci):
        log.info("Ešte neuplynuli %s h, končím.", IMHD_INTERVAL_H)
        return
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write("ran=true\n")
    session = make_session()
    notify = make_webhook_notify(session)
    try:
        monitor = ImhdMonitor(session, db, notify)
        if speci:  # rýchla kontrola špeciálnych vozov ide prvá, aby ju nezdržala dlhá hlavná kontrola
            try:
                await monitor.check_speci(test=speci_now, only=SPECI_ONLY)
                if not speci_now:
                    meta_set(db, "speci_date", local_now().strftime("%Y-%m-%d"))   # dnes už hotovo
            except Exception:
                log.exception("Kontrola špeciálnych vozov zlyhala")
            db.commit()
        if xmas:
            await send_xmas(session, db, notify, manual=xmas_now)
        if not full:
            if summary:  # len zhrnutie dňa
                await monitor.refresh_watched()
                await monitor.send_summary(mark=not summary_now)
            db.commit()
            return
        if BLOB_ENABLED:
            b = BlobMonitor(session, db, notify)
            try:
                await b.cycle()
                if b.baseline:
                    meta_set(db, "blob_baseline", "1")
                    n = db.execute("SELECT COUNT(*) FROM blobs").fetchone()[0]
                    await notify(BLOB_CHANNEL_ID, "DPB blob monitor", f"✅ Sledujem {n} súborov. Odteraz hlásim nové a zmenené.")
            except Exception:
                log.exception("blob cycle zlyhal")

        await monitor.check_all()
        if summary_due(db):
            await monitor.send_summary()
        db.commit()
    finally:
        await session.close()


# ----------------------------------------------------------------------------- imhd.sk/ba/vyprava (len táto stránka)
VYPRAVA_PAIR_RE = re.compile(r"([0-9A-Za-z]+(?:\s*\+\s*[0-9A-Za-z]+)*)\s*/\s*(\d+[A-Za-z]?)")


def is_nad_line(line):
    """Linky náhradnej autobusovej dopravy: X1, X3, X32, ..."""
    return bool(re.fullmatch(r"[Xx]\d+", str(line or "").strip()))


def parse_vyprava(html):
    """Stránka 'Výprava ku dňu D.M.RRRR': tabuľka Linka | Vozidlá, vozidlá v tvare '7455/12' (spojené '7917+7918/17b').
    Vráti (dátum alebo None, [(linka, poradie, [EVČ, ...])])."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html or "", "html.parser")
    m = re.search(r"ku\s+d[ňn]u\s+(\d{1,2}\.\s*\d{1,2}\.\s*\d{4})", soup.get_text(" "))
    date = re.sub(r"\s+", "", m[1]) if m else None
    rows = []
    for tr in soup.find_all("tr"):
        cells = tr.find_all(["td", "th"])
        if len(cells) < 2:
            continue
        line = cells[0].get_text(" ", strip=True)
        if not line or line.lower() == "linka":
            continue
        for v in VYPRAVA_PAIR_RE.finditer(cells[1].get_text(" ", strip=True)):
            rows.append((line, v[2], [e.strip() for e in v[1].split("+")]))
    return date, rows


def vyprava_covers(rows, line, order):
    """Pri poradí s písmenom (98/2a, 98/2b) vozidlá, ktoré toto vozidlo hradí: poradie bez písmena a všetky
    nižšie písmená na tej istej linke. [(poradie, 'EVČ')] v poradí /2, /2a, ...; bez písmena = []."""
    m = re.fullmatch(r"(\d+)([A-Za-z])", order or "")
    if not m:
        return []
    base, letter = m[1], m[2].lower()
    wanted = [base] + [base + chr(c) for c in range(ord("a"), ord(letter))]
    found = {o.lower(): "+".join(e) for ln, o, e in rows if ln == line}
    return [(o, found[o]) for o in wanted if o in found]


def covers_text(covers):
    """'Vozidlo hradí vozidlo:' / 'Vozidlo hradí vozidlá:' s riadkmi '#EVČ (typ)' (pri viacerých s '/poradie')."""
    if not covers:
        return ""
    def veh(evc):
        typ = vehicle_type(evc)
        return f"#{evc}" + (f" ({typ})" if typ else "")
    if len(covers) == 1:
        return f"Vozidlo hradí vozidlo:\n{veh(covers[0][1])}"
    return "Vozidlo hradí vozidlá:\n" + "\n".join(f"/{o} {veh(e)}" for o, e in covers)


def vyprava_hits(rows, watched):
    """Sledované vozidlá vo výprave: [(evč, typ, linka, poradie)]; watched = [(evč, typ, id)] z watch_evc.txt."""
    types = {evc: typ for evc, typ, _ in watched}
    return [(evc, types[evc], line, order) for line, order, evcs in rows for evc in evcs if evc in types]


def load_vyprava_state():
    try:
        with open(VYPRAVA_STATE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_vyprava_state(st):
    with open(VYPRAVA_STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)


async def run_vyprava(test_file=None):
    """Raz za hodinu načíta JEDINÚ stránku imhd.sk/ba/vyprava a na Discord pošle sledované vozidlá, ktoré pribudli.
    Poistky: samostatný príznak VYPRAVA_ENABLED, max 24 požiadaviek za deň, min. odstup 55 min, jeden pokus bez
    opakovania (pri chybe sa počká na ďalšiu hodinu). test_file = lokálny HTML súbor: bez siete a bez Discordu."""
    watched = load_watched_evc()
    if test_file:
        with open(test_file, encoding="utf-8") as f:
            date, rows = parse_vyprava(f.read())
        print(f"dátum: {date}, riadkov vozidiel: {len(rows)}")
        for hit in vyprava_hits(rows, watched):
            print("sledovaný voz vo výprave:", hit)
        return
    if not VYPRAVA_ENABLED:
        log.info("Sledovanie imhd.sk/ba/vyprava je vypnuté (VYPRAVA_ENABLED), nesťahujem nič.")
        return
    if not WEBHOOK_URL:
        raise SystemExit("Nastav DISCORD_WEBHOOK_URL")
    now, today = time.time(), local_now().strftime("%Y-%m-%d")
    st = load_vyprava_state()
    if st.get("day") != today:   # nový deň: nový počítadlo požiadaviek
        st["day"], st["requests"] = today, 0
    if st["requests"] >= VYPRAVA_MAX_PER_DAY:
        log.info("Denný limit %d požiadaviek na imhd.sk/ba/vyprava vyčerpaný, končím.", VYPRAVA_MAX_PER_DAY)
        save_vyprava_state(st)
        return
    if VYPRAVA_FORCE:
        log.info("Ručné spustenie: odstup medzi požiadavkami sa preskakuje (denný limit platí ďalej).")
    elif now - float(st.get("last_ts", 0)) < VYPRAVA_MIN_GAP_MIN * 60:
        log.info("Posledná požiadavka bola pred menej než %d min, končím.", VYPRAVA_MIN_GAP_MIN)
        save_vyprava_state(st)
        return
    if not watched:
        log.info("watch_evc.txt je prázdny, nie je čo sledovať.")
        return
    st["requests"] += 1
    st["last_ts"] = now
    save_vyprava_state(st)   # počíta sa aj pri chybe, aby sa nikdy nepresiahol limit
    session = make_session()
    try:
        try:
            async with session.get(VYPRAVA_URL) as r:
                status, html = r.status, (await r.text() if r.status == 200 else "")
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            log.warning("imhd.sk/ba/vyprava: chyba %r, skúsim o hodinu", e)
            return
        if status != 200:
            log.warning("imhd.sk/ba/vyprava: HTTP %s, skúsim o hodinu (bez opakovania)", status)
            return
        date, rows = parse_vyprava(html)
        notify = make_webhook_notify(session)
        if not rows:
            with open("vyprava_debug.html", "w", encoding="utf-8") as f:
                f.write(html)
            if st.get("warned") != today:   # upozornenie najviac raz za deň
                st["warned"] = today
                await notify(IMHD_CHANNEL_ID, "Výprava z imhd.sk",
                             "⚠️ Stránku výpravy sa nepodarilo prečítať (nenašiel som tabuľku vozidiel). Možno sa zmenila.", None)
            return
        date = date or today_str()
        seen = {k for k in st.get("seen", []) if k.startswith(date + "|")}   # staré dni sa zabúdajú
        badges = {}
        hits = vyprava_hits(rows, watched)
        # NAD (linky X..): každá linka náhradnej dopravy vo výprave sa hlási ako NAD (celá linka naraz, ako pri ručnej
        # NAD), aj keď na nej nie je žiadny sledovaný voz; sledovaný voz sa navyše hlási ako obyčajné vypravenie
        for line in sorted({ln for ln, _, _ in rows if is_nad_line(ln)}):
            entries = sorted({(int(o), e, "") for ln, o, evcs in rows if ln == line and o.isdigit() for e in evcs})
            if not entries:
                continue
            sig = hashlib.md5(",".join(f"{o}:{e}" for o, e, _ in entries).encode()).hexdigest()[:10]
            key = f"{date}|nad|{line}|{sig}"
            if key in seen:
                continue
            seen.add(key)
            await send_manual_nad(session, notify, date, line.upper(), entries)
            log.info("NAD %s z výpravy: %d vozidiel", line, len(entries))
        for evc, typ, line, order in hits:
            key = f"{date}|{evc}|{line}/{order}"
            if key in seen:
                continue
            seen.add(key)
            badge = await fetch_line_image(session, line, badges)
            text, image = run_card(badge, date, line, order, CARD_STYLES.get(evc), "Vo výprave")
            if covers_text(vyprava_covers(rows, line, order)):
                text += "\n\n" + covers_text(vyprava_covers(rows, line, order))
            await notify(IMHD_CHANNEL_ID, f"EVČ {label_of(evc, typ)}", text, VYPRAVA_URL, image)
            log.info("Vo výprave: %s %s/%s", evc, line, order)
        # záložné vozidlo: pri sledovanom voze na L/6 sa objaví L/6a (6b, ...) = porucha, zapisuje sa ako náhradný voz
        for evc, typ, line, order in hits:
            if not order.isdigit() or is_nad_line(line):
                continue
            for line2, order2, evcs2 in rows:
                if line2 != line or not re.fullmatch(rf"{order}[A-Za-z]", order2):
                    continue
                evc2 = "+".join(evcs2)
                key = f"{date}|nahr|{evc}|{line}/{order2}|{evc2}"
                if key in seen:
                    continue
                seen.add(key)
                await send_substitute(session, notify, date, f"{line}/{order}", evc2, "", "", broken=evc)
                log.info("Náhradný voz za %s na %s/%s: %s (%s)", evc, line, order, evc2, order2)
        st["seen"] = sorted(seen)
        save_vyprava_state(st)
    finally:
        await session.close()


async def run_webhook():
    """Režim bez bota: len posiela embedy cez webhook."""
    session = make_session()
    db = open_db()
    notify = make_webhook_notify(session)

    log.info("Štart v webhook režime")
    try:
        await asyncio.gather(BlobMonitor(session, db, notify).loop(),
                             ImhdMonitor(session, db, notify).loop())
    finally:
        await session.close()


def run_discord():
    if WEBHOOK_URL:
        asyncio.run(run_webhook())
        return
    import discord

    class WatchBot(discord.Client):
        async def setup_hook(self):
            self.session = make_session()
            self.db = open_db()
            asyncio.create_task(self.start_monitors())

        async def notify(self, channel_id, title, desc, url=None, image=None, content=None, ping=None, image_url=None):
            try:
                ch = self.get_channel(channel_id) or await self.fetch_channel(channel_id)
                embed = discord.Embed(title=title[:256] or None, description=desc[:4000] or None, url=url,
                                      colour=discord.Colour.orange())
                extra = {}
                if image_url and not image:
                    embed.set_image(url=image_url)
                if image:
                    embed.set_image(url="attachment://linka.png")
                    extra["file"] = discord.File(io.BytesIO(image), filename="linka.png")
                if content:
                    extra["content"] = content[:2000]
                    extra["allowed_mentions"] = discord.AllowedMentions(
                        users=[discord.Object(id=int(ping))] if ping else [], everyone=False, roles=False)
                await ch.send(embed=embed, **extra)
            except Exception:
                log.exception("Nepodarilo sa poslať správu do kanála %s", channel_id)

        async def start_monitors(self):
            await self.wait_until_ready()
            log.info("Prihlásený ako %s", self.user)
            asyncio.create_task(BlobMonitor(self.session, self.db, self.notify).loop())
            asyncio.create_task(ImhdMonitor(self.session, self.db, self.notify).loop())

        async def close(self):
            await self.session.close()
            await super().close()

    if not TOKEN or not CHANNEL_ID:
        raise SystemExit("Nastav DISCORD_TOKEN a CHANNEL_ID v .env (pozri .env.example)")
    WatchBot(intents=discord.Intents.default()).run(TOKEN)


# ----------------------------------------------------------------------------- test režimy
async def test_id(vid):
    imhd_disabled_exit()
    async with make_session() as s:
        m = ImhdMonitor(s, open_db(":memory:"), None)
        status, page = await m.fetch(vid)
        print("status:", status)
        if page:
            data = parse_vehicle(page)
            print(json.dumps(data, ensure_ascii=False, indent=2) if data else "parser: stránka nevyzerá ako vozidlo")
            if data:
                print("aktuálne EVČ:", evc_of(data))


def imhd_disabled_exit():
    if not IMHD_ENABLED:
        raise SystemExit("SŤAHOVANIE Z imhd.sk JE VYPNUTÉ (IMHD_ENABLED=0). Test sa nespustí.")


async def test_nad(line):
    imhd_disabled_exit()
    async with make_session() as s:
        m = ImhdMonitor(s, open_db(":memory:"), None)
        url = NAD_URL.format(line=line.lower())
        status, page = await m.fetch_url(url)
        print("URL:", url, "| status:", status, "| dnes:", today_str())
        if page:
            records, has_table = parse_line_search(page, line)
            print("tabuľka nájdená v HTML zo servera:", has_table, "| záznamov pre linku:", len(records))
            if not has_table:
                renderer = PageRenderer()
                try:
                    rendered = await renderer.get(url)
                finally:
                    await renderer.close()
                if rendered:
                    records, has_table = parse_line_search(rendered, line)
                    print("po vykreslení v prehliadači: tabuľka nájdená:", has_table, "| záznamov:", len(records))
                else:
                    print("vykreslenie v prehliadači zlyhalo (pozri log vyššie)")
            for r in records[:15]:
                print("  ", r, "->", nad_section(r["line"], r["order"]) or "úsek nepoznám")
            if not has_table:
                soup = BeautifulSoup(page, "html.parser")
                hints = sorted(set(re.findall(r"[\w./:-]*(?:ajax|json|api|datatable)[\w./:?=&-]*", page, re.I)))[:10]
                print("tipy na dynamické načítanie:", hints or "žiadne")
                print("form (action, method):", [(f.get("action"), f.get("method")) for f in soup.find_all("form")])
                print("skripty (src):", [x["src"] for x in soup.find_all("script", src=True)][:20])
                inline = [ln.strip()[:200] for sc in soup.find_all("script") if not sc.get("src")
                          for ln in (sc.string or "").splitlines()
                          if re.search(r"ajax|fetch\(|XMLHttpRequest|\$\.(get|post)|vyprava|datatable", ln, re.I)]
                print("relevantné riadky inline skriptov:", inline[:15] or "žiadne")
                print("začiatok textu:", " ".join(soup.get_text(" ").split())[:300])
                fname = f"nad_debug_{line}.html"
                with open(fname, "w", encoding="utf-8") as f:
                    f.write(page)
                print(f"celé HTML som uložil do {fname}")


async def test_speci(vid):
    imhd_disabled_exit()
    async with make_session() as s:
        m = ImhdMonitor(s, open_db(":memory:"), None)
        url = IMHD_URL.format(id=vid)
        status, page = await m.fetch_url(url)
        print("vozidlo:", url, "| status:", status)
        if not page:
            return
        data = parse_vehicle(page)
        print("vypravenia:", data["dispatch"][:5] if data else "stránku som nevedel prečítať")
        type_url = find_type_link(page, url)
        print("stránka typu:", type_url)
        if type_url:
            status, type_page = await m.fetch_url(type_url)
            img = find_schematic_url(type_page, type_url) if type_page else None
            print("obrázok:", img)
            if img:
                png = await m.download_image(img)
                print("stiahnuté bajtov:", len(png) if png else "nepodarilo sa")


# ----------------------------------------------------------------------------- ručné vypravenie (bez imhd.sk)
def parse_manual_date(text):
    """'6.12.2026', '06.12.', '6. 12. 2026' alebo '2026-12-06' -> '6.12.2026' (ako na imhd). Prázdne = dnes."""
    text = (text or "").strip()
    if not text:
        return today_str()
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if m:
        year, month, day = map(int, m.groups())
    else:
        m = re.fullmatch(r"(\d{1,2})\.\s*(\d{1,2})(?:\.\s*(\d{4})?)?", text)
        if not m:
            raise ValueError(f"Dátum '{text}' nerozumiem. Použi napr. 6.12.2026, 6.12. alebo 2026-12-06.")
        day, month = int(m[1]), int(m[2])
        year = int(m[3]) if m[3] else int(today_str().rsplit(".", 1)[1])
    try:
        datetime(year, month, day)
    except ValueError:
        raise ValueError(f"Dátum '{text}' neexistuje.") from None
    return f"{day}.{month}.{year}"


def parse_manual_run(text):
    """'91/1' -> ('91', '1'): linka a poradie. Linka môže mať aj písmená a pomlčku (X32, H130-A, ❄).
    'ZV-A/' (lomka bez poradia) -> ('ZV-A', ''): zapíše sa len linka, poradie sa nezobrazí.
    Poradie môže byť aj písmeno/značka (X3/x -> ('X3', 'x'))."""
    m = re.fullmatch(r"\s*(\S+?)\s*/\s*([0-9A-Za-z]{1,4})?\s*", text or "")
    if not m:
        raise ValueError(f"Linku a poradie '{text}' nerozumiem. Použi tvar linka/poradie, napr. 91/1, X32/4 alebo ZV-A/ (bez poradia).")
    order = m[2] or ""   # číslo (bez núl na začiatku) alebo značka z písmen, napr. X3/x
    return m[1], str(int(order)) if order.isdigit() else order


def parse_manual_nad(text):
    """Nový zápis: 'X4: 4248 SOR NB 18/81, 3223 Solaris New Urbino 18/82' (EVČ [typ]/poradie, oddelené čiarkou).
    Hviezdička v type sa zobrazí ako čiarka (Iveco Urbanway 10*5M -> 10,5M), lebo čiarka oddeľuje vozidlá.
    Starý zápis stále funguje: 'X3: 21 4274 SOR NB 18 + 22 4301 + 31 4310' -> ('X3', [(21, '4274', 'SOR NB 18'), (22, '4301', ''), ...]),
    zoradené podľa poradia. Linka je na začiatku (s dvojbodkou alebo aj bez nej, ak nie je číslo), potom záznamy
    'poradie EVČ [typ]' oddelené znakom +. Typ je nepovinný."""
    raw = (text or "").strip()
    if ":" in raw:
        line, rest = raw.split(":", 1)
    else:
        head = raw.split(None, 1)
        line, rest = (head[0], head[1] if len(head) > 1 else "") if head else ("", "")
        if line.isdigit():
            raise ValueError(f"Na začiatku chýba linka. Použi napr. X3: 21 4274 + 22 4301 (zadané: '{raw}').")
    line = line.strip().upper()
    if not re.fullmatch(r"[A-Z0-9❄][\w-]{0,9}", line):
        raise ValueError(f"Linke '{line}' nerozumiem. Použi napr. X3: 21 4274 + 22 4301.")
    entries = []
    for chunk in re.split(r"[+;,\n]", rest):
        chunk = chunk.strip()
        if not chunk:
            continue
        m = re.fullmatch(r"#?(\S+)(?:\s+(.*?))?\s*/\s*(\d{1,3})", chunk)
        if m:   # nový zápis: 'EVČ [typ]/poradie', napr. 4248 SOR NB 18/81
            entries.append((int(m[3]), m[1].lstrip("#"), " ".join((m[2] or "").split()).replace("*", ",")))
            continue
        tokens = chunk.split()
        if not re.fullmatch(r"\d{1,3}", tokens[0]) or len(tokens) < 2:
            raise ValueError(f"Záznam '{chunk}' nerozumiem. Použi tvar EVČ [typ]/poradie, napr. 4248 SOR NB 18/81.")
        entries.append((int(tokens[0]), tokens[1].lstrip("#"), " ".join(tokens[2:]).replace("*", ",")))
    return line, sorted(entries, key=lambda e: e[0])   # bez vozidiel (len X60): hlásenie 'zatiaľ nedetekoval'


NAD_NO_VEHICLES = "ZATIAĽ NEDETEKOVAL VOZIDLÁ NA TRASE, PODĽA EIT ALE JAZDÍ"


def nad_groups(line, entries, route=""):
    """[(poradie, EVČ, typ)] -> [(názov úseku | None, [(poradie, 'EVČ typ')])] podľa NAD_SECTIONS, zoradené podľa poradia.
    Linky s náhodným poradím (NAD_NOTES) a poradia bez úseku idú do jednej skupiny bez názvu / s upozornením."""
    route = " ".join((route or "").split())
    if not entries:   # linka bez vozidiel: trasa zadaná ručne, inak jediný známy úsek linky
        sections = NAD_SECTIONS.get(line.upper(), ())
        return [(route or (sections[0][2] if len(sections) == 1 else None), [])]
    if route:         # ručne zadaná trasa prepíše úseky podľa poradia
        return [(route, [(o, label_of(e, t)) for o, e, t in sorted(entries, key=lambda x: x[0])])]
    groups, order_of = {}, []
    for order, evc, typ in sorted(entries, key=lambda e: e[0]):
        if line in NAD_NOTES:
            title = None
        else:
            title = nad_section(line, order) or "Poradie bez priradeného úseku"
        if title not in groups:
            groups[title] = []
            order_of.append(title)
        groups[title].append((order, label_of(evc, typ)))
    return [(t, groups[t]) for t in order_of]


def render_nad(date, line, badge_png, groups):
    """Jeden obrázok hlásenia NAD: hore linka a 'NÁHRADNÁ DOPRAVA (dátum)', pod tým úseky a pod každým riadky
    'poradie  EVČ typ'. Výška sa prispôsobí počtu záznamov. Vráti PNG (priehľadné pozadie) alebo None."""
    try:
        from PIL import Image, ImageDraw
        width, margin = 2000, 96
        f_title, f_sec, f_row = load_font(124), load_font(96), load_font(104)
        stroke, dark = 3, (40, 40, 40, 255)
        badge = None
        if badge_png:
            badge = Image.open(io.BytesIO(badge_png)).convert("RGBA")
            badge = badge.crop(badge.getchannel("A").getbbox() or (0, 0) + badge.size)
            badge = badge.resize((max(1, round(badge.width * 160 / badge.height)), 160), Image.LANCZOS)
        title = f"NÁHRADNÁ DOPRAVA ({date})" if badge else f"NÁHRADNÁ DOPRAVA {line} ({date})"
        x_title = margin + (badge.width + 40 if badge else 0)
        size = 124
        while size > 50 and load_font(size).getlength(title) > width - x_title - margin:
            size -= 4
        f_title = load_font(size)
        row_h, sec_h = 124, 120
        height = 40 + 190 + sum((sec_h if t else 0) + max(len(r), 1) * row_h + 30 for t, r in groups) + 40
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        if badge:
            img.alpha_composite(badge, (margin, 40 + (160 - badge.height) // 2 + 10))
        draw.text((x_title, 40 + 130), title, font=f_title, fill="white", anchor="ls",
                  stroke_width=stroke, stroke_fill=dark)
        y = 40 + 190
        for sec, rows in groups:
            if sec:
                draw.text((margin, y + 84), sec, font=f_sec, fill=(255, 205, 70, 255), anchor="ls",
                          stroke_width=stroke, stroke_fill=dark)
                y += sec_h
            if not rows:   # žiadne vozidlo: oznam namiesto riadkov
                f_note = load_font(104)
                while f_note.size > 40 and f_note.getlength(NAD_NO_VEHICLES) > width - 2 * margin:
                    f_note = load_font(f_note.size - 4)
                draw.text((margin, y + 88), NAD_NO_VEHICLES, font=f_note, fill="white", anchor="ls",
                          stroke_width=stroke, stroke_fill=dark)
                y += row_h
            for order, vehicle in rows:
                draw.text((margin + 190, y + 88), f"/{order}", font=f_row, fill="white", anchor="rs",
                          stroke_width=stroke, stroke_fill=dark)
                draw.text((margin + 230, y + 88), vehicle, font=f_row, fill="white", anchor="ls",
                          stroke_width=stroke, stroke_fill=dark)
                y += row_h
            y += 30
        out = io.BytesIO()
        img.save(out, "PNG", optimize=True)
        return out.getvalue()
    except Exception:
        log.exception("Nepodarilo sa zložiť obrázok NAD")
        return None


async def send_manual_nad(session, notify, date, line, entries, route=""):
    """Hlásenie NAD (náhradnej dopravy): jedna správa s jedným obrázkom, na ktorom sú všetky poradia, vozidlá
    a úseky (podľa NAD_SECTIONS). Nič sa nesťahuje z imhd.sk; bez odkazu na imhd; neukladá sa do zhrnutia.
    Keď sa obrázok nedá zložiť, pošle sa pôvodný text (jedna správa na záznam)."""
    badge = await fetch_line_image(session, line, {})
    image = render_nad(date, line, badge, nad_groups(line, entries, route))
    if image is None:
        image = (compose_badge_image(badge, left="NAD") if badge else None) or badge
        if not entries:
            await notify(IMHD_CHANNEL_ID, f"NAD {line}", f"NAD **{line}**, {date}" + (f"\ntrasa: {route}" if route else "")
                         + f"\n{NAD_NO_VEHICLES.capitalize()}", None, image)
        for order, evc, typ in entries:
            await notify(IMHD_CHANNEL_ID, f"NAD {line}", nad_text(line, order, label_of(evc, typ), date), None, image)
        return
    text = f"NAD **{line}**, {date}" + (f"\ntrasa: {route}" if route else "") \
        + (f"\njazdí: {NAD_NOTES[line]}" if line in NAD_NOTES and not route else "")
    await notify(IMHD_CHANNEL_ID, f"NAD {line}", text, None, image)


MANUAL_STORE = os.getenv("MANUAL_STORE", "manual_runs.json")   # ručne zadané vypravenia (z nich ide zhrnutie dňa)
MANUAL_KEEP_DAYS = 14


def load_manual_runs(path=None):
    """[{'date': '6.12.2026', 'line': '91', 'order': '1', 'evc': '215', 'typ': 'T2'}]; chýbajúci súbor = prázdne."""
    try:
        with open(path or MANUAL_STORE, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    keys = {"date", "line", "order", "evc"}
    return [e for e in data if isinstance(e, dict) and keys <= set(e)] if isinstance(data, list) else []


def record_manual_run(date, run, evc, typ="", path=None):
    """Zapíše ručne zadané vypravenie (rovnaké sa nezapíše dvakrát) a zahodí záznamy staršie ako MANUAL_KEEP_DAYS.
    Vráti True, ak pribudol nový záznam."""
    line, order = run
    entry = {"date": date, "line": line, "order": order, "evc": evc, "typ": typ}
    entries = load_manual_runs(path)
    new = entry not in entries
    if new:
        entries.append(entry)
    try:
        now = datetime.now(ZoneInfo(TIMEZONE))
    except Exception:
        now = datetime.now()
    today = (now.year, now.month, now.day)

    def fresh(e):
        try:
            y, m, d = day_key(f"{e['date']} -")
            return (datetime(*today) - datetime(y, m, d)).days <= MANUAL_KEEP_DAYS
        except ValueError:
            return False

    save_manual_runs([e for e in entries if fresh(e)], path)
    return new


def save_manual_runs(entries, path=None):
    target = path or MANUAL_STORE
    tmp = f"{target}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=1)
    os.replace(tmp, target)


def entries_for_date(entries, date):
    """Záznamy z jedného dňa v poradí, v akom boli zadané (podľa nich sa číslujú v zozname)."""
    return [e for e in entries if day_key(f"{e['date']} -") == day_key(f"{date} -")]


def manual_line(e):
    return f"EVČ {label_of(e['evc'], e.get('typ'))}: {e['line']}/{e['order']}"   # 'ZV-A/' = bez poradia


def format_manual_list(date, entries):
    day = entries_for_date(entries, date)
    if not day:
        return "Žiadne ručne zadané záznamy."
    return "\n".join(f"{i}. {manual_line(e)}" for i, e in enumerate(day, 1))


def parse_remove_spec(spec, count):
    """'2', '1,3', '2-4' alebo 'all' -> zoradený zoznam indexov (od 0) v zozname dĺžky count."""
    text = (spec or "").strip().lower()
    if text in ("all", "vsetko", "všetko", "vsetky", "všetky", "*"):
        return list(range(count))
    picked = set()
    for part in re.split(r"[,;\s]+", text):
        if not part:
            continue
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
        if not m:
            raise ValueError(f"'{part}' nerozumiem. Použi číslo zo zoznamu (2), viac čísel (1,3), rozsah (2-4) alebo all.")
        lo = int(m[1])
        hi = int(m[2] or lo)
        if lo < 1 or hi < lo or hi > count:
            raise ValueError(f"Záznam '{part}' v zozname nie je (v zozname je záznamov: {count}).")
        picked.update(range(lo - 1, hi))
    return sorted(picked)


def match_remove_entries(spec, day_entries):
    """Zápis 'EVČ: linka/poradie' (napr. '7402: 4/18'; viac cez , ; alebo +; '7402:' = všetky služby vozidla)
    -> indexy zhodných záznamov (od 0) v day_entries. Nezhoda = ValueError, nič sa nezmaže."""
    picked = set()
    for part in re.split(r"[,;+]", spec):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"#?(\S+?)\s*:\s*(?:(\S+?)\s*/\s*([0-9A-Za-z]{0,4}))?", part)
        if not m:
            raise ValueError(f"'{part}' nerozumiem. Použi tvar EVČ: linka/poradie, napr. 7402: 4/18.")
        evc, line, order = m[1], (m[2] or "").upper(), (m[3] or "").lower()
        hits = [i for i, e in enumerate(day_entries)
                if str(e["evc"]).lstrip("#") == evc
                and (not line or (str(e["line"]).upper() == line and str(e["order"]).lower() == str(int(order) if order.isdigit() else order)))]
        if not hits:
            raise ValueError(f"Záznam '{part}' sa medzi dnešnými ručnými záznamami nenašiel (pozri manual_list).")
        picked.update(hits)
    return sorted(picked)


def remove_manual_runs(date, spec, path=None, dry=False):
    """Zmaže záznamy daného dňa podľa čísel zo zoznamu ('2', '1,3', '2-4', 'all') alebo zápisu '7402: 4/18'
    (EVČ: linka/poradie). dry=True len overí a vráti,
    čo by sa zmazalo. Pri chybnom zadaní vyhodí ValueError a nič sa nezmení."""
    entries = load_manual_runs(path)
    wanted = day_key(f"{date} -")
    day = [i for i, e in enumerate(entries) if day_key(f"{e['date']} -") == wanted]
    if ":" in (spec or ""):   # zápis 'EVČ: linka/poradie'
        idx = match_remove_entries(spec, [entries[i] for i in day])
    else:
        idx = parse_remove_spec(spec, len(day))
    chosen = {day[i] for i in idx}
    removed = [e for i, e in enumerate(entries) if i in chosen]
    if not dry and removed:
        save_manual_runs([e for i, e in enumerate(entries) if i not in chosen], path)
    return removed


async def send_manual_run(session, notify, date, run, evc, typ="", inserted=False):
    """Pošle oznámenie o vypravení presne v takom vzhľade, ako keby ho našiel bot na imhd.sk (vianočný podklad
    podľa EVČ vrátane), ale údaje sú zadané ručne. Nič sa nesťahuje z imhd.sk ani sa neukladá do databázy;
    jediné sieťové volanie je obrázok linky, ak nie je v line_images/ (Wikimedia Commons).
    Bez odkazu na imhd, lebo ten by potreboval ID vozidla."""
    line, order = run
    badge = await fetch_line_image(session, line, {})
    text, image = run_card(badge, date, line, order, CARD_STYLES.get(evc), inserted=inserted)
    await notify(IMHD_CHANNEL_ID, f"EVČ {label_of(evc, typ)}", text, None, image)
    return text, image


SUB_STRIP_COLORS = {"6833": (7, 58, 129)}   # EVČ pokazeného vozu -> pevná farba pásu NÁHRADNÝ VOZ (vianočný trolejbus)


def compose_substitute(base_png, vehicle, time_text, flank_png=None, strip_color=None):
    """Pod obrázok vypravenia (karta alebo obrázok linky) dopíše 'NÁHRADNÝ VOZ:', typ a EVČ vozidla a menším
    písmom 'PREDPOKLADANÝ ČAS HRADENIA <čas>'. flank_png = výstražný trojuholník, ktorý sa dá po bokoch
    (pri obrázku linky vedľa linky, pri karte vedľa nadpisu). Vráti PNG alebo None."""
    try:
        from PIL import Image, ImageDraw
        base = Image.open(io.BytesIO(base_png)).convert("RGBA")
        opaque = base.size == tuple(CARD_SIZE)   # karta má plné pozadie, obrázok linky je priehľadný
        flank = Image.open(io.BytesIO(flank_png)).convert("RGBA") if flank_png else None
        w = max(base.width + (2 * (base.height + 30) if flank and not opaque else 0), 720)

        def fit(text, size):   # zmenší písmo, aby sa riadok zmestil na šírku
            f = load_font(size)
            while size > 20 and f.getlength(text) > w - 60:
                size -= 2
                f = load_font(size)
            return f

        lines = [("NÁHRADNÝ VOZ:", fit("NÁHRADNÝ VOZ:", 64))]
        if vehicle:
            lines.append((vehicle, fit(vehicle, 64)))
        if time_text:
            t = f"PREDPOKLADANÝ ČAS HRADENIA {time_text}"
            lines.append((t, fit(t, 38)))
        pad, gap = 28, 14
        heights = [f.getbbox(t)[3] for t, f in lines]
        extra = pad * 2 + sum(heights) + gap * (len(lines) - 1)
        if strip_color and opaque:   # pevná farba pásu (napr. vianočný trolejbus)
            fill = tuple(strip_color) + (255,)
        elif opaque:   # karta: pás v hlavnej farbe karty
            small = base.convert("RGB").resize((200, 137), Image.BOX)   # najčastejšia farba karty = jej podklad
            fill = max(small.getcolors(200 * 137))[1] + (255,)
        else:
            fill = (0, 0, 0, 0)
        img = Image.new("RGBA", (w, base.height + extra), fill)
        img.alpha_composite(base, ((w - base.width) // 2, 0))
        draw = ImageDraw.Draw(img)
        y = base.height + pad

        def tri(height, cy_top):   # trojuholník vľavo aj vpravo, vysoký `height`, od y = cy_top
            t = flank.resize((max(1, round(flank.width * height / flank.height)), height), Image.LANCZOS)
            img.alpha_composite(t, (30, cy_top))
            img.alpha_composite(t, (w - 30 - t.width, cy_top))

        if flank and not opaque:   # linka s poradím medzi dvoma výstrahami
            tri(base.height, 0)
        for n, ((t, f), h) in enumerate(zip(lines, heights)):
            if flank and opaque and n == 0:   # karta: výstrahy po bokoch nadpisu
                tri(h + 20, y - 10)
            draw.text((w // 2, y), t, font=f, fill="white", anchor="mt", stroke_width=3, stroke_fill=(30, 30, 30, 255))
            y += h + gap
        out = io.BytesIO()
        (img.convert("RGB") if opaque else img).save(out, "PNG", optimize=True)
        return out.getvalue()
    except Exception:
        log.exception("Nepodarilo sa zložiť obrázok náhradného vozu")
        return None


def parse_sub(text):
    """'ZV-A/32' -> ('ZV-A', '32'); '32' alebo '/32' -> (None, '32') (bez pôvodnej linky je v strede trojuholník)."""
    m = re.fullmatch(r"\s*(\S*?)\s*/\s*(\d{1,3})\s*", text or "") or re.fullmatch(r"\s*()(\d{1,3})\s*", text or "")
    if not m:
        raise ValueError(f"Náhradný voz: '{text}' nerozumiem. Zadaj poradie (2) alebo pôvodnú linku a poradie (ZV-A/32).")
    return (m[1] or None), m[2]


async def send_substitute(session, notify, date, sub, evc, typ, time_text, broken=""):
    """Ručné hlásenie náhradného vozu (trvalá funkcia, bez imhd.sk). sub = 'linka/poradie' pokazeného vozu
    (alebo len poradie). Obrázok: [výstraha] pôvodná linka /poradie [výstraha], pod tým NÁHRADNÝ VOZ:, typ a EVČ
    a predpokladaný čas hradenia. Tematický podklad, ak ho má EVČ pokazeného vozu."""
    line, order = parse_sub(sub)
    typ = typ or vehicle_type(evc)
    warn = local_line_image("⚠")
    badge = await fetch_line_image(session, line, {}) if line else None
    style = CARD_STYLES.get(broken or evc)
    if badge:   # pôvodná linka v strede a výstrahy po bokoch
        text, image = run_card(badge, date, line, order, style, heading="Náhradný voz")
        flank = warn
    else:       # bez linky je výstraha sama v strede
        text, image = run_card(warn, date, "⚠", order, style, heading="Náhradný voz")
        flank = None
        if line:
            text += f", linka **{line}**"
    if broken:
        text += f" (za pokazený voz **{broken}**)"
    vehicle = " ".join(x for x in (typ, evc) if x)
    if image and warn:
        image = compose_substitute(image, vehicle, time_text, flank, SUB_STRIP_COLORS.get(broken or evc)) or image
    else:
        text += f" – náhradný voz {vehicle}" + (f", predpokladaný čas hradenia {time_text}" if time_text else "")
    await notify(IMHD_CHANNEL_ID, f"Náhradný voz {label_of(evc, typ)}", text, None, image)
    return text, image


GEO_URL = "https://geoportal.bratislava.sk/hSite/rest/services/Hosted/mhd_vozidla/FeatureServer/0/query"
GEO_ROUTE_TYPES = {0: "električka", 3: "autobus", 11: "trolejbus"}   # GTFS číselník; neznáma hodnota sa vypíše tak, ako je


def known_evc_types():
    """EVČ -> typ vozidla z watch_evc.txt (riadky 'EVČ (Typ)'); zdroj živých polôh typ vozidla neobsahuje."""
    types = {}
    if os.path.exists(EVC_WATCH_FILE):
        for raw in open(EVC_WATCH_FILE, encoding="utf-8-sig"):
            m = re.match(r"\s*#?(\w+)\s*\(([^)]*)\)", raw)
            if m and not raw.lstrip().startswith("#"):
                types[m[1]] = m[2].strip()
    return types


class GeoEmpty(RuntimeError):
    """Vrstva mhd_vozidla je dostupná, ale neobsahuje žiadne vozidlo (všetky záznamy sú prázdne)."""


async def geo_diagnostics(session):
    """Keď zdroj nevráti žiadne vozidlo, do logu vypíše, čo vrstva obsahuje (počty podľa polí, čas poslednej úpravy)."""
    base = GEO_URL.rsplit("/query", 1)[0]
    async def get(url, **params):
        try:
            async with session.get(url, params={"f": "json", **params}) as r:
                return await r.json(content_type=None)
        except Exception as e:
            return {"chyba": repr(e)}
    for name, where in (("všetky", "1=1"), ("vehiclenumber", "vehiclenumber IS NOT NULL"),
                        ("routenumber", "routenumber IS NOT NULL"), ("lastmodified", "lastmodified IS NOT NULL"),
                        ("gpslatitude", "gpslatitude IS NOT NULL"), ("updateage", "updateage IS NOT NULL")):
        log.info("Geoportál počet [%s]: %s", name, await get(base + "/query", where=where, returnCountOnly="true"))
    meta = await get(base)
    keep = {k: meta.get(k) for k in ("currentVersion", "editingInfo", "timeInfo", "serviceItemId", "hasStaticData",
                                     "supportsAppend", "maxRecordCount", "isDataVersioned", "modelName", "extent")}
    log.info("Geoportál vrstva: %s", json.dumps(keep, ensure_ascii=False)[:1500])
    info = await get(base.rsplit("/", 1)[0])
    log.info("Geoportál služba: %s", json.dumps({k: info.get(k) for k in ("serviceDescription", "description",
             "copyrightText", "capabilities", "editorTrackingInfo")}, ensure_ascii=False)[:1200])
    last = await get(base + "/query", where="1=1", outFields="objectid", orderByFields="objectid DESC",
                     resultRecordCount="3", returnGeometry="false")
    log.info("Geoportál posledné objectid: %s", json.dumps(last.get("features"), ensure_ascii=False)[:400])
    return {"total": (await get(base + "/query", where="1=1", returnCountOnly="true")).get("count"),
            "edit": (meta.get("editingInfo") or {}).get("lastEditDate")}


async def fetch_live_vehicles(session):
    """Všetky aktuálne vozidlá z otvorených dát hl. m. Bratislavy (ArcGIS FeatureServer mhd_vozidla, ~30 s obnova).
    Jedna požiadavka (maxRecordCount 10000). Vráti zoznam atribútov; pri chybe výnimku RuntimeError."""
    # vrstva obsahuje tisíce prázdnych záznamov (samé null), preto sa pýtame len na vyplnené vozidlá
    params = {"where": "vehiclenumber IS NOT NULL", "outFields": "*", "returnGeometry": "false", "f": "json"}
    try:
        async with session.get(GEO_URL, params=params) as r:
            data = await r.json(content_type=None)
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
        raise RuntimeError(f"geoportál sa nepodarilo načítať: {e!r}") from e
    if "error" in data:
        raise RuntimeError(f"geoportál vrátil chybu: {data['error']}")
    feats = data.get("features", [])
    log.info("Geoportál: kľúče odpovede %s, %d záznamov (prekročený limit: %s), ukážka: %s", sorted(data), len(feats),
             data.get("exceededTransferLimit"),
             json.dumps(feats[:3], ensure_ascii=False)[:1200])
    if not feats:
        raise GeoEmpty(await geo_diagnostics(session))
    return [f.get("attributes") or {} for f in feats]


def describe_vehicle(v, types=None, now=None):
    """Atribúty jedného vozidla -> (EVČ, typ, linka, text správy). Smer = routename (iný údaj zdroj nemá)."""
    types = known_evc_types() if types is None else types
    evc = str(v.get("vehiclenumber") or "").strip().lstrip("#")
    mode = GEO_ROUTE_TYPES.get(v.get("routetype")) or v.get("mode") or (
        f"typ dopravy {v.get('routetype')}" if v.get("routetype") is not None else "")
    typ = types.get(evc, "") or vehicle_type(evc)
    line = str(v.get("routenumber") if v.get("routenumber") not in (None, 0) else "").strip()
    rows = [f"**EVČ:** {evc or '?'}" + (f" ({typ})" if typ else " (model vozidla zdroj neuvádza)"),
            f"**Doprava:** {mode or '?'}",
            f"**Linka:** {line or '?'}",
            f"**Smer / trasa:** {v.get('routename') or '?'}",
            "**Poradie:** zdroj ho neposkytuje"]
    lat, lon = v.get("gpslatitude"), v.get("gpslongitude")
    if lat is not None and lon is not None:
        rows.append(f"**Poloha:** [{lat:.5f}, {lon:.5f}](https://www.google.com/maps?q={lat},{lon})")
    ts = v.get("lastmodified")
    if isinstance(ts, (int, float)):
        t = datetime.fromtimestamp(ts / 1000, timezone.utc).astimezone(local_now().tzinfo)
        rows.append(f"**Posledná aktualizácia:** {t:%H:%M:%S}" +
                    (f" (vek údaja {v['updateage']:g} s)" if isinstance(v.get("updateage"), (int, float)) else ""))
    return evc, typ, line, "\n".join(rows)


async def send_random_vehicle(session, notify, vehicles=None, count=5):
    """Ručne: vyberie náhodné vozidlá z živých polôh a každé pošle zvlášť: EVČ, typ, linku, smer a polohu (+ karta)."""
    vehicles = await fetch_live_vehicles(session) if vehicles is None else vehicles
    unique = {str(v.get("vehiclenumber") or "").strip(): v for v in vehicles}   # každý voz len raz
    unique.pop("", None)
    if not unique:
        await notify(IMHD_CHANNEL_ID, "Náhodné vozidlo", "Zdroj živých polôh teraz nevrátil žiadne vozidlo.", None)
        return []
    fresh = [v for v in unique.values() if isinstance(v.get("updateage"), (int, float)) and v["updateage"] <= 600]
    pool = fresh or list(unique.values())
    chosen = random.sample(pool, min(count, len(pool)))
    badges = {}
    for i, v in enumerate(chosen, 1):
        evc, typ, line, text = describe_vehicle(v)
        badge = await fetch_line_image(session, line, badges) if line else None
        image = run_card(badge, today_str(), line, "", CARD_STYLES.get(evc), heading="Náhodné vozidlo")[1] if badge else None
        note = "" if fresh else "\n⚠️ Údaj je starší ako 10 minút alebo má neznámy vek."
        await notify(IMHD_CHANNEL_ID, f"Náhodné vozidlo {i}/{len(chosen)}: EVČ {label_of(evc, typ)}",
                     text + note + f"\n\n_(z {len(unique)} vozidiel v zdroji)_", None, image)
    return chosen


async def run_manual(args):
    """Ručné záznamy: --run (pošle kartu a zapíše do zhrnutia), --remove (zmaže podľa čísel zo zoznamu),
    --list (vypíše záznamy dňa). Dá sa kombinovať; poradie: zmazať, pridať, vypísať."""
    try:
        date = parse_manual_date(args.date)
        run = parse_manual_run(args.run) if (args.run or "").strip() else None
    except ValueError as e:
        raise SystemExit(str(e))
    remove = (args.remove or "").strip()
    nad = None
    if (args.nad or "").strip():
        try:
            nad = parse_manual_nad(args.nad)
        except ValueError as e:
            raise SystemExit(str(e))
    sub = (args.sub or "").strip()
    if sub:
        try:
            parse_sub(sub)
        except ValueError as e:
            raise SystemExit(str(e))
    rnd = getattr(args, "random", False)
    msg_title = " ".join((getattr(args, "msg_title", "") or "").split())
    msg_text = (getattr(args, "msg_text", "") or "").replace("\\n", "\n").strip()
    msg_image = (getattr(args, "msg_image", "") or "").strip()
    if msg_image and not re.match(r"https?://\S+$", msg_image):
        raise SystemExit("Obrázok správy má byť odkaz začínajúci http:// alebo https://.")
    msg = bool(msg_title or msg_text or msg_image)
    if not (run or remove or args.list or nad or sub or rnd or msg):
        raise SystemExit("Nie je čo robiť: zadaj linku/poradie (--run), náhradný voz (--sub), NAD (--nad), vlastnú správu (--msg-*), --random, čo zmazať (--remove) alebo --list.")
    evc = (args.evc or "").strip().lstrip("#").strip()
    if (run or sub) and not evc:
        raise SystemExit("Chýba evidenčné číslo vozidla (--evc).")
    typ = " ".join((args.typ or "").split()) or vehicle_type(evc)
    if not args.preview and not WEBHOOK_URL:
        raise SystemExit("Nastav DISCORD_WEBHOOK_URL (alebo použi --preview súbor.png, nič sa potom nepošle).")
    if remove:
        try:   # vopred overené, aby sa pri chybnom zadaní nič nezmenilo ani neposlalo
            remove_manual_runs(date, remove, dry=True)
        except ValueError as e:
            raise SystemExit(str(e))
    session = make_session()
    try:
        if args.preview:
            async def notify(channel_id, title, desc, url=None, image=None, content=None, ping=None, image_url=None):
                print(f"{title}\n{desc}" + (f"\nobrázok: {image_url}" if image_url else ""))
                if image:
                    with open(args.preview, "wb") as f:
                        f.write(image)
                    print(f"obrázok uložený do {args.preview} (na Discord sa nič neposlalo)")
        else:
            notify = make_webhook_notify(session)
        removed = []
        if remove:   # náhľad nič nemaže
            removed = remove_manual_runs(date, remove, dry=bool(args.preview))
            log.info("Zmazané ručné záznamy: %d", len(removed))
        if run:
            await send_manual_run(session, notify, date, run, evc, typ, getattr(args, "inserted", False))
            if not args.preview:   # náhľad je len skúška: do zhrnutia dňa sa nezapisuje
                new = record_manual_run(date, run, evc, typ)
                log.info("Zapísané do %s%s", MANUAL_STORE, "" if new else " (rovnaký záznam tam už bol)")
            log.info("Ručné vypravenie %s %s/%s, EVČ %s: hotovo (imhd.sk sa nevolalo)", date, run[0], run[1], evc)
        if rnd:   # náhodné vozidlo z otvorených dát mesta (nie z imhd.sk); nič sa nezapisuje
            try:
                await send_random_vehicle(session, notify)
            except GeoEmpty as e:
                info = e.args[0] or {}
                edit = info.get("edit")
                when = datetime.fromtimestamp(edit / 1000, timezone.utc).strftime("%d.%m.%Y") if edit else "neznámy"
                await notify(IMHD_CHANNEL_ID, "Náhodné vozidlo: zdroj je prázdny",
                             f"Vrstva `mhd_vozidla` na geoportal.bratislava.sk je dostupná, ale **neobsahuje žiadne vozidlo**: "
                             f"má {info.get('total', '?')} záznamov a v žiadnom nie je číslo vozidla, linka ani poloha "
                             f"(všetko `null`). Posledná úprava vrstvy: **{when}**. Živé polohy z tohto zdroja teraz nejdú.",
                             None)
            except RuntimeError as e:
                log.error("%s", e)
                await notify(IMHD_CHANNEL_ID, "⚠️ Náhodné vozidlo", str(e)[:1500], None)
        if sub:   # trvalá funkcia: nezapisuje sa do zhrnutia dňa
            await send_substitute(session, notify, date, sub, evc, typ, " ".join((args.time or "").split()),
                                  (args.broken or "").strip().lstrip("#"))
            log.info("Náhradný voz %s, poradie %s, EVČ %s: hotovo", date, sub, evc)
        if msg:   # vlastná správa: stačí nadpis, text alebo obrázok (nič z toho sa nezapisuje)
            await notify(IMHD_CHANNEL_ID, msg_title, msg_text, None, None, image_url=msg_image or None)
            log.info("Vlastná správa odoslaná")
        if nad:
            await send_manual_nad(session, notify, date, nad[0], nad[1], " ".join((args.nad_route or "").split()))
            log.info("Ručná NAD %s: %d hlásení (imhd.sk sa nevolalo)", nad[0], len(nad[1]))
        if args.list or remove:
            parts = []
            if remove:
                parts.append("🗑 **Zmazané:**\n" + "\n".join(f"• {manual_line(e)}" for e in removed) if removed
                             else "Nič na zmazanie.")
                if args.preview and removed:
                    parts[-1] += "\n(náhľad: nič sa v skutočnosti nezmazalo)"
            parts.append(("**Zostáva:**\n" if remove else "") + format_manual_list(date, load_manual_runs()))
            await notify(IMHD_CHANNEL_ID, f"Ručne zadané vypravenia ({date})", "\n\n".join(parts))
        if not args.preview:   # súbor má existovať vždy, aby sa dal uložiť do cache
            save_manual_runs(load_manual_runs())
    finally:
        await session.close()


async def test_blob():
    async def printer(ch, title, desc, url=None):
        print(f"- {title}\n  {desc}\n  {url}")

    async with make_session() as s:
        db = sqlite3.connect(":memory:")
        db.executescript("CREATE TABLE blobs(url TEXT PRIMARY KEY, etag TEXT, lastmod TEXT, size TEXT, status INTEGER);"
                         "CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT);")
        m = BlobMonitor(s, db, printer)
        m.baseline = False
        listed = await m.list_container()
        print("výpis kontajnera:", f"{len(listed)} súborov" if listed is not None else "nedostupný")
        print("odkazy zo stránok:", sorted(await m.scrape_pages()))
        print("watchlist:", sorted(m.watchlist()))
        await m.cycle()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--test-id", type=int, help="stiahne a vyparsuje jedno vozidlo, bez Discordu")
    ap.add_argument("--test-nad", metavar="LINKA", help="stiahne a vyparsuje výpravu linky (napr. X1), bez Discordu")
    ap.add_argument("--once", action="store_true", help="jeden prechod a koniec (webhook; pre GitHub Actions)")
    ap.add_argument("--test-blob", action="store_true", help="jeden cyklus blob monitora, výpis do konzoly")
    ap.add_argument("--scheduled", action="store_true", help="s --once: beží len ak je čas na ďalšiu kontrolu")
    ap.add_argument("--summary", action="store_true", help="s --once: hneď pošle len zhrnutie dnešnej výpravy")
    ap.add_argument("--xmas", action="store_true", help="s --once: hneď pošle len vianočnú výpravu z dpb.sk")
    ap.add_argument("--speci-test", action="store_true",
                    help="s --once: hneď pošle posledné vypravenie špeciálnych vozov zo speci.txt (bez pingu); "
                         "filter cez env SPECI_ONLY=EVČ alebo ID")
    ap.add_argument("--test-speci", type=int, metavar="ID", help="prečíta špeciálny voz (ID vozidla), bez Discordu")
    ap.add_argument("--manual", action="store_true",
                    help="pošle ručne zadané vypravenie na Discord, bez imhd.sk (--run, --evc, voliteľne --date, --typ)")
    ap.add_argument("--date", default=os.getenv("MANUAL_DATE", ""), help="s --manual: dátum (6.12.2026), prázdne = dnes")
    ap.add_argument("--run", default=os.getenv("MANUAL_RUN", ""), help="s --manual: linka/poradie, napr. 91/1")
    ap.add_argument("--evc", default=os.getenv("MANUAL_EVC", ""), help="s --manual: evidenčné číslo vozidla")
    ap.add_argument("--typ", default=os.getenv("MANUAL_TYP", ""), help="s --manual: typ vozidla, napr. T2")
    ap.add_argument("--inserted", action="store_true", default=os.getenv("MANUAL_INSERTED", "") == "true",
                    help="s --manual --run: vložené poradie (poradie menšie, pod ním VLOŽENÉ PORADIE)")
    ap.add_argument("--random", action="store_true", default=os.getenv("MANUAL_RANDOM", "") == "true",
                    help="s --manual: pošle 5 náhodných vozidiel z živých polôh (geoportal.bratislava.sk): EVČ, typ, linka, smer")
    ap.add_argument("--sub", default=os.getenv("MANUAL_SUB", ""), metavar="LINKA/PORADIE",
                    help="s --manual: náhradný voz za pokazený voz z tejto linky/poradia, napr. ZV-A/32 (alebo len poradie) (--evc, --typ, --time); trvalá funkcia")
    ap.add_argument("--broken", default=os.getenv("MANUAL_BROKEN", ""), help="s --sub: EVČ pokazeného vozidla (podľa neho sa vyberie podklad)")
    ap.add_argument("--time", default=os.getenv("MANUAL_TIME", ""), help="s --manual --sub: čas hradenia, napr. 4:00-5:00")
    ap.add_argument("--nad", default=os.getenv("MANUAL_NAD", ""), metavar="TEXT",
                    help="s --manual: hlásenie NAD, napr. \"X4: 4248 SOR NB 18/81, 3223 Solaris New Urbino 18/82\" (úsek určí bot podľa poradia)")
    ap.add_argument("--vyprava", action="store_true",
                    help="raz za hodinu: načíta LEN imhd.sk/ba/vyprava (max 24 požiadaviek denne) a ohlási sledované vozidlá; vyžaduje VYPRAVA_ENABLED=1")
    ap.add_argument("--vyprava-test", metavar="SÚBOR.html", help="rozparsuje uložený HTML súbor výpravy (bez siete a bez Discordu)")
    ap.add_argument("--msg-title", default=os.getenv("MANUAL_MSG_TITLE", ""), help="s --manual: nadpis vlastnej správy (nepovinný)")
    ap.add_argument("--msg-text", default=os.getenv("MANUAL_MSG_TEXT", ""), help="s --manual: text vlastnej správy (nepovinný; \\n = nový riadok)")
    ap.add_argument("--msg-image", default=os.getenv("MANUAL_MSG_IMAGE", ""), help="s --manual: odkaz na obrázok vlastnej správy (nepovinný)")
    ap.add_argument("--nad-route", default=os.getenv("MANUAL_NAD_ROUTE", ""), metavar="TRASA",
                    help="s --nad: ručne zadaná trasa, ktorá prepíše úseky určené podľa poradia (aj pri linke bez vozidiel)")
    ap.add_argument("--list", action="store_true", help="s --manual: vypíše ručné záznamy za deň (--date, predvolene dnes)")
    ap.add_argument("--remove", default=os.getenv("MANUAL_REMOVE", ""), metavar="ČÍSLA",
                    help="s --manual: zmaže ručné záznamy dňa podľa čísel zo zoznamu: 2, 1,3, 2-4 alebo all")
    ap.add_argument("--preview", metavar="SÚBOR.png",
                    help="s --manual: obrázok len uloží do súboru, na Discord nič neposiela")
    args = ap.parse_args()
    if args.vyprava_test:
        asyncio.run(run_vyprava(args.vyprava_test))
    elif args.vyprava:
        asyncio.run(run_vyprava())
    elif args.manual:
        asyncio.run(run_manual(args))
    elif args.test_id:
        asyncio.run(test_id(args.test_id))
    elif args.test_nad:
        asyncio.run(test_nad(args.test_nad))
    elif args.test_blob:
        asyncio.run(test_blob())
    elif args.test_speci:
        asyncio.run(test_speci(args.test_speci))
    elif args.once:
        asyncio.run(run_once(args.scheduled, args.summary, args.xmas, args.speci_test))
    else:
        run_discord()
