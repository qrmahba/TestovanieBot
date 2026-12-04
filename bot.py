#!/usr/bin/env python3
"""
Discord bot, ktorý sleduje:
  1) dpba.blob.core.windows.net  - nové / zmenené súbory (cestovné poriadky a pod.)
  2) imhd.sk/ba/vozidlo/<id>      - zmeny na stránkach vozidiel (komentáre = odstávky/nehody,
                                    fotky, technické údaje)

Admin pridáva sledované evidenčné čísla do súboru watch_evc.txt (pre ne sa hlásia aj nové vypravenia).

Spustenie:      python bot.py
Test parsera:   python bot.py --test-id 10094
Test blobov:    python bot.py --test-blob
"""
import argparse
import asyncio
import html as htmllib
import io
import json
import logging
import os
import re
import sqlite3
import time
import xml.etree.ElementTree as ET
from urllib.parse import quote, unquote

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
USER_AGENT = os.getenv("USER_AGENT", "dpb-imhd-watcher/1.0 (https://github.com/qrmahba/TestovanieBot)")
LINE_IMG_URL = "https://commons.wikimedia.org/wiki/Special:FilePath/Linka_{line}_(Bratislava).svg?width=120"

# imhd.sk
IMHD_URL = os.getenv("IMHD_URL", "https://imhd.sk/ba/vozidlo/{id}/x")
IMHD_MIN_ID = env_int("IMHD_MIN_ID", 1)
IMHD_MAX_ID = env_int("IMHD_MAX_ID", 15000)
IMHD_CONCURRENCY = env_int("IMHD_CONCURRENCY", 3)        # paralelné requesty
IMHD_DELAY = env_float("IMHD_DELAY", 0.4)                # pauza (s) po každom requeste na workera
IMHD_CYCLE_MIN = env_float("IMHD_CYCLE_MIN", 60)         # min. odstup medzi štartmi cyklov (min)
IMHD_MAX_MINUTES = env_float("IMHD_MAX_MINUTES", 0)      # poistka: max dĺžka jedného prechodu (0 = bez limitu)
IMHD_MISSING_RECHECK_H = env_float("IMHD_MISSING_RECHECK_H", 12)  # neexistujúce ID kontrolovať max raz za X hodín

# Azure blob
BLOB_BASE = os.getenv("BLOB_BASE", "https://dpba.blob.core.windows.net/media")
BLOB_PREFIX = os.getenv("BLOB_PREFIX", "Default/Dokumenty/")
BLOB_PAGES = [p.strip() for p in os.getenv("BLOB_PAGES", "https://www.dpb.sk/").split(",") if p.strip()]
BLOB_WATCH_FILE = os.getenv("BLOB_WATCH_FILE", "blob_watch.txt")
BLOB_INTERVAL_MIN = env_float("BLOB_INTERVAL_MIN", 30)
IMHD_INTERVAL_H = env_float("IMHD_INTERVAL_H", 2)        # interval od prvého spustenia (--once --scheduled)
EVC_WATCH_FILE = os.getenv("EVC_WATCH_FILE", "watch_evc.txt")

EVC_KEY = "Evidenčné číslo"
DISPATCH_KEY = "Posledné záznamy o vypravení"
# kolonky, ktorých zmena sa hlási pri všetkých vozidlách
TRACKED_FIELDS = ("Štátne evidenčné číslo vozidla (EČV/ŠPZ)", "Depo", "Reklamy",
                  "Rekonštrukcie a úpravy", "Doplňujúce informácie")
DATE_RE = re.compile(r"\b\d{1,2}\.\s?\d{1,2}\.\s?\d{4}\b")

BLOB_RE = re.compile(r"https?://dpba\.blob\.core\.windows\.net/[^\s\"'<>)\\]+", re.I)
KEYWORDS = re.compile(r"nehod|havár|kolíz|poruch|odstav|výluk|požiar|zrážk", re.I)


# ----------------------------------------------------------------------------- db
def open_db():
    db = sqlite3.connect(DB_PATH)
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
    anchor = soup.find(string=re.compile(r"^\s*Evidenčné číslo\s*:?"))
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
    return [(k, v) for k, v in rows if k]


def parse_dispatch(text):
    """'10.11.2026 83 /12 16.8.2026 83 /1 N34 /1' -> ['10.11.2026 83/12', ...]"""
    text = re.sub(r"\s*/\s*", "/", text)
    dates = list(DATE_RE.finditer(text))
    out = []
    for i, d in enumerate(dates):
        end = dates[i + 1].start() if i + 1 < len(dates) else len(text)
        date = d.group().replace(" ", "")
        for run in re.findall(r"(?<![\w/])[A-Z]{0,2}\d{1,3}[A-Z]?/\d{1,3}(?![\w/])", text[d.end():end]):
            out.append(f"{date} {run}")
    return out


def load_watched_evc():
    """Riadky 'EVČ (Typ) - ID', napr. '215 (T2) - 165'. Typ aj ID sú voliteľné.
    Vráti [(evč, typ alebo '', id alebo 0)]."""
    out = []
    if os.path.exists(EVC_WATCH_FILE):
        for line in open(EVC_WATCH_FILE, encoding="utf-8-sig"):
            line = line.split("#", 1)[0].strip()
            m = re.match(r"([^\s(]+)\s*(?:\((.*)\))?\s*(?:[-–—]\s*(\d+))?$", line)
            if m:
                out.append((m.group(1), (m.group(2) or "").strip(), int(m.group(3) or 0)))
            elif line:
                log.warning("watch_evc: nerozumiem riadku %r", line)
    return list(dict.fromkeys(out))


def newest_runs(records):
    """Všetky záznamy s najnovším dátumom ('4.12.2026 9/61'); môže ich byť viac."""
    def day(r):
        d, m, y = r.split(" ", 1)[0].split(".")
        return int(y), int(m), int(d)
    if not records:
        return []
    top = max(map(day, records))
    return [r for r in records if day(r) == top]


def compose_run_image(badge_png, order):
    """Obrázok linky a vpravo od neho '/poradie'. Vráti PNG, alebo None ak sa to nedá."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        badge = Image.open(io.BytesIO(badge_png)).convert("RGBA")
        h = badge.height
        size = int(h * 0.74)
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)
        except OSError:
            font = ImageFont.load_default(size)
        text, stroke, gap = f"/{order}", max(1, h // 60), max(4, h // 10)
        left, top, right, bottom = font.getbbox(text, stroke_width=stroke)
        img = Image.new("RGBA", (badge.width + gap + right - left + stroke, h), (0, 0, 0, 0))
        img.paste(badge, (0, 0))
        ImageDraw.Draw(img).text((badge.width + gap - left, (h - (bottom - top)) // 2 - top), text, font=font,
                                 fill="white", stroke_width=stroke, stroke_fill=(40, 40, 40, 255))
        out = io.BytesIO()
        img.save(out, "PNG")
        return out.getvalue()
    except Exception:
        log.exception("Nepodarilo sa zložiť obrázok vypravenia")
        return None


def norm_type(t):
    return " ".join((t or "").split()).casefold()


def label_of(evc, typ, vid=0):
    base = f"{evc} ({typ})" if typ else evc
    return f"{base} - {vid}" if vid else base


def resolve_watched(db):
    """Pre každý riadok z watch_evc nájde vozidlá. Vráti [((evč, typ, id), zhody, všetky s tým evč)]."""
    by_evc, by_id = {}, {}
    for vid, state in db.execute("SELECT id, state FROM vehicles WHERE missing=0 AND state IS NOT NULL"):
        data = json.loads(state)
        by_evc.setdefault(evc_of(data), []).append((vid, data))
        by_id[vid] = data
    out = []
    for evc, typ, wanted in load_watched_evc():
        same = by_evc.get(evc, [])
        if wanted:  # ID má prednosť pred EVČ a typom
            hits = [(wanted, by_id[wanted])] if wanted in by_id else []
        elif typ:
            hits = [x for x in same if norm_type(x[1]["specs"].get("Typ")) == norm_type(typ)]
        else:
            hits = same if len(same) == 1 else []  # viac vozidiel s rovnakým EVČ -> treba typ alebo ID
        out.append(((evc, typ, wanted), hits, same))
    return out


async def fetch_line_image(session, line, cache):
    if line not in cache:
        cache[line] = None
        try:
            async with session.get(LINE_IMG_URL.format(line=quote(line))) as r:
                if r.status == 200 and r.content_type.startswith("image/") and "svg" not in r.content_type:
                    cache[line] = await r.read()
                else:
                    log.warning("Obrázok linky %s: HTTP %s %s", line, r.status, r.content_type)
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            log.warning("Obrázok linky %s: %r", line, e)
    return cache[line]


def evc_of(state):
    return (state["specs"].get(EVC_KEY) or "").lstrip("#").strip()


def parse_vehicle(page_html):
    """Vráti dict so stavom vozidla alebo None, ak stránka nie je stránka vozidla."""
    soup = BeautifulSoup(page_html, "html.parser")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()

    # --- všetky kolonky z tabuľky vozidla (aj vypravenia, tie sa ukladajú zvlášť)
    specs, dispatch = {}, []
    for label, cell in spec_rows(soup):
        if label.startswith("Posledné záznamy"):
            dispatch = parse_dispatch(clean(cell))
        else:
            specs[label] = cell_value(cell)
    if not specs.get(EVC_KEY):
        return None

    title = soup.title.get_text(strip=True).split(" • ")[0] if soup.title else ""

    # --- fotky (galeria-media/<číslo>); prílohy v komentároch majú /f/ a sem nepatria
    photos = {}
    for a in soup.find_all("a", href=True):
        m = re.search(r"galeria-media/(\d+)", a["href"])
        if m:
            t = " ".join(a.get_text(" ").split())
            if t or m.group(1) not in photos:
                photos[m.group(1)] = t

    # --- komentáre: každý má odkaz "Ohodnotiť kladne"; blok = najväčší predok s presne jedným takým
    rate_re = re.compile(r"^\s*Ohodnotiť kladne")
    rate_links = [a for a in soup.find_all("a") if rate_re.match(a.get_text())]
    comments = {}
    for rl in rate_links:
        node = rl
        while node.parent is not None and node.parent.name not in ("body", "html"):
            cnt = sum(1 for a in node.parent.find_all("a") if rate_re.match(a.get_text()))
            if cnt > 1:
                break
            node = node.parent
        # číslo komentára = prvý odkaz tvaru ?dfpi=N#N v bloku
        num = None
        for a in node.find_all("a", href=True):
            m = re.search(r"dfpi=(\d+)#(\d+)$", a["href"])
            if m and m.group(1) == m.group(2):
                num = m.group(1)
                break
        if num is None:
            continue
        txt = " ".join(node.get_text(" ").split())
        txt = re.sub(r"Ohodnotiť (kladne|záporne)( \d+)?", "", txt)
        txt = re.sub(r"\s*Odpovedať\s*", " ", txt)
        comments[num] = " ".join(txt.split())

    return {"title": title, "specs": specs, "dispatch": dispatch, "photos": photos, "comments": comments}


def diff_vehicle(old, new):
    """Zmeny sledovaných kolóniek a nové komentáre (nehody). Ostatné sa len ukladá."""
    out = []
    for k in TRACKED_FIELDS:
        before, after = old["specs"].get(k), new["specs"].get(k)
        if before != after:
            out.append(f"🛠 **{k}:** {before or '—'} → {after or '—'}")
    for n, t in new["comments"].items():
        if n not in old["comments"]:
            flag = "🚨 " if KEYWORDS.search(t) else ""
            out.append(f"{flag}💬 **Nový komentár #{n}**\n> {t[:700]}")
    return out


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

    @staticmethod
    def new_stats():
        return {"checked": 0, "changes": 0, "errors": 0, "vehicles": 0, "unparsed": 0}

    async def send_run(self, vid, data, record, heading="Nové vypravenie"):
        """record = '3.12.2026 91/1' -> obrázok linky 91 a poradie 1."""
        date, run = record.split(" ", 1)
        line, order = run.split("/", 1)
        badge = await fetch_line_image(self.session, line, self.line_images)
        image = compose_run_image(badge, order) if badge else None
        text = f"{heading}: **{date}**"
        if image is None:
            image = badge
            text += f", poradie **{order}**" if badge else f", linka **{line}/{order}**"
        await self.notify(IMHD_CHANNEL_ID, f"EVČ {label_of(evc_of(data), data['specs'].get('Typ'))}",
                          text, IMHD_URL.format(id=vid), image)

    async def fetch(self, vid):
        url = IMHD_URL.format(id=vid)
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
            return
        new = parse_vehicle(page) if status == "ok" else None
        if new:
            self.stats["vehicles"] += 1
        row = self.db.execute("SELECT state, missing FROM vehicles WHERE id=?", (vid,)).fetchone()
        now = time.time()

        if new is None and status == "ok" and row and row[0]:
            # známe vozidlo, ale stránku sa nepodarilo prečítať - starý stav nechaj tak
            self.stats["unparsed"] += 1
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
            seen = old.get("dispatch", [])
            runs = [x for x in newest_runs(new["dispatch"]) if x not in seen]
            if runs and seen and runs[0] not in newest_runs(runs + seen):
                runs = []  # najnovší záznam zmizol - staršie sa neohlasujú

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

    async def worker(self, q):
        while True:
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

    async def run_cycle(self):
        self.stats = self.new_stats()
        self.pending_missing = []
        self.truncated = False
        self.changed, self.new_runs = [], {}
        self.watched = {vid for _, hits, _ in resolve_watched(self.db) for vid, _ in hits}
        wanted = {i for _, _, i in load_watched_evc() if i}
        self.watched |= wanted
        self.deadline = time.time() + IMHD_MAX_MINUTES * 60 if IMHD_MAX_MINUTES else 0
        rows = {r[0]: r[1:] for r in self.db.execute("SELECT id, missing, checked, state FROM vehicles")}
        recent = time.time() - IMHD_MISSING_RECHECK_H * 3600
        ids = [i for i in sorted(set(range(IMHD_MIN_ID, IMHD_MAX_ID + 1)) | wanted)
               if i in wanted or not (i in rows and rows[i][0] == 1 and rows[i][1] > recent)]
        # najprv sledované vozidlá, potom tie, ktoré najdlhšie neboli skontrolované
        ids.sort(key=lambda i: (i not in self.watched, rows[i][1] if i in rows else 0, i))
        q = asyncio.Queue()
        for i in ids:
            q.put_nowait(i)
        await asyncio.gather(*[self.worker(q) for _ in range(IMHD_CONCURRENCY)])
        if self.stats["vehicles"]:
            now = time.time()
            self.db.executemany("INSERT OR IGNORE INTO vehicles(id,state,missing,checked) VALUES(?,NULL,1,?)",
                                [(i, now) for i in self.pending_missing])
        self.db.commit()

    async def announce_watched(self):
        """Potvrdí novo pridané riadky z watch_evc (bez technických údajov)."""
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
        t0 = time.time()
        self.first_database = self.baseline
        await self.run_cycle()
        s = self.stats
        took = (time.time() - t0) / 60
        total = self.db.execute("SELECT COUNT(*) FROM vehicles WHERE missing=0").fetchone()[0]
        info = (f"Skontrolované ID: {s['checked']} za {took:.1f} min\nVozidiel v databáze: {total}\n"
                f"Chyby sťahovania: {s['errors']}, neprečítané stránky: {s['unparsed']}")
        if s["checked"] and not s["vehicles"]:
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
            info += "\n\n**Zmenené popisy / nehody:**\n" + "\n".join(
                f"EVČ {evc}: {IMHD_URL.format(id=vid)}" for vid, evc in self.changed[:30])
            if len(self.changed) > 30:
                info += f"\n… a ďalších {len(self.changed) - 30}"
        watched = [(label_of(*k), vid) for k, hits, _ in resolve_watched(self.db) for vid, _ in hits]
        if watched and not self.first_database:
            info += "\n\n**Výprava sledovaných vozidiel:**\n" + "\n".join(
                f"EVČ {name}: " + (f"nové záznamy: {self.new_runs[vid]}" if vid in self.new_runs else "bez zmeny")
                for name, vid in watched)
        if not self.baseline:
            await self.announce_watched()
        await self.notify(IMHD_CHANNEL_ID, title, info)
        log.info("%s | %s", title, info.replace("\n", " | "))

    async def loop(self):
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

    async def notify(channel_id, title, desc, url=None, image=None):
        embed = {"title": title[:256], "description": desc[:4000], "color": 0xE67E22}
        if url:
            embed["url"] = url
        async with lock:  # webhook limit ~30 správ/min
            for _ in range(5):
                try:
                    if image:
                        embed["image"] = {"url": "attachment://linka.png"}
                        form = aiohttp.FormData()
                        form.add_field("payload_json", json.dumps({"embeds": [embed]}))
                        form.add_field("files[0]", image, filename="linka.png", content_type="image/png")
                        body = {"data": form}
                    else:
                        body = {"json": {"embeds": [embed]}}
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


def claim_slot(db, scheduled, now=None):
    """Drží rytmus každých IMHD_INTERVAL_H hodín od prvého spustenia. Ručné spustenie beží vždy."""
    now = now or time.time()
    step = IMHD_INTERVAL_H * 3600
    due = float(meta_get(db, "next_due") or 0)
    if scheduled and due and now < due - 60:
        return False
    if not due:
        due = now
    while due - 60 <= now:
        due += step
    meta_set(db, "next_due", str(due))
    return True


async def run_once(scheduled=False):
    """Jeden prechod všetkého a koniec (pre GitHub Actions / cron)."""
    if not WEBHOOK_URL:
        raise SystemExit("Nastav DISCORD_WEBHOOK_URL")
    db = open_db()
    if not claim_slot(db, scheduled):
        log.info("Ešte neuplynuli %s h, končím.", IMHD_INTERVAL_H)
        return
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write("ran=true\n")
    session = make_session()
    notify = make_webhook_notify(session)
    try:
        b = BlobMonitor(session, db, notify)
        try:
            await b.cycle()
            if b.baseline:
                meta_set(db, "blob_baseline", "1")
                n = db.execute("SELECT COUNT(*) FROM blobs").fetchone()[0]
                await notify(BLOB_CHANNEL_ID, "DPB blob monitor", f"✅ Sledujem {n} súborov. Odteraz hlásim nové a zmenené.")
        except Exception:
            log.exception("blob cycle zlyhal")

        await ImhdMonitor(session, db, notify).check_all()
        db.commit()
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

        async def notify(self, channel_id, title, desc, url=None, image=None):
            try:
                ch = self.get_channel(channel_id) or await self.fetch_channel(channel_id)
                embed = discord.Embed(title=title[:256], description=desc[:4000], url=url,
                                      colour=discord.Colour.orange())
                extra = {}
                if image:
                    embed.set_image(url="attachment://linka.png")
                    extra["file"] = discord.File(io.BytesIO(image), filename="linka.png")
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
    async with make_session() as s:
        m = ImhdMonitor(s, sqlite3.connect(":memory:"), None)
        status, page = await m.fetch(vid)
        print("status:", status)
        if page:
            data = parse_vehicle(page)
            print(json.dumps(data, ensure_ascii=False, indent=2) if data else "parser: stránka nevyzerá ako vozidlo")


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
    ap.add_argument("--once", action="store_true", help="jeden prechod a koniec (webhook; pre GitHub Actions)")
    ap.add_argument("--test-blob", action="store_true", help="jeden cyklus blob monitora, výpis do konzoly")
    ap.add_argument("--scheduled", action="store_true", help="s --once: beží len ak je čas na ďalšiu kontrolu")
    args = ap.parse_args()
    if args.test_id:
        asyncio.run(test_id(args.test_id))
    elif args.test_blob:
        asyncio.run(test_blob())
    elif args.once:
        asyncio.run(run_once(args.scheduled))
    else:
        run_discord()
