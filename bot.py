#!/usr/bin/env python3
"""
Discord bot, ktorý sleduje:
  1) dpba.blob.core.windows.net  - nové / zmenené súbory (cestovné poriadky a pod.)
  2) imhd.sk/ba/vozidlo/<id>      - zmeny na stránkach vozidiel (komentáre = odstávky/nehody,
                                    fotky, technické údaje)

Spustenie:      python bot.py
Test parsera:   python bot.py --test-id 10094
Test blobov:    python bot.py --test-blob
"""
import argparse
import asyncio
import html as htmllib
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
USER_AGENT = os.getenv("USER_AGENT", "dpb-imhd-watcher/1.0 (hobby Discord bot)")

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
def parse_vehicle(page_html):
    """Vráti dict so stavom vozidla alebo None, ak stránka nie je stránka vozidla."""
    soup = BeautifulSoup(page_html, "html.parser")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()

    # --- technické údaje: <ul> kde je položka "Evidenčné číslo: ..."
    specs = {}
    anchor_li = None
    for li in soup.find_all("li"):
        if " ".join(li.get_text(" ").split()).startswith("Evidenčné číslo"):
            anchor_li = li
            break
    if anchor_li is None:
        return None
    ul = anchor_li.parent
    for li in ul.find_all("li", recursive=False):
        txt = " ".join(li.get_text(" ").split())
        if ":" in txt:
            k, v = txt.split(":", 1)
            specs[k.strip()] = v.strip()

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

    return {"title": title, "specs": specs, "photos": photos, "comments": comments}


def diff_vehicle(old, new):
    out = []
    for k, v in new["specs"].items():
        if k not in old["specs"]:
            out.append(f"🛠 **{k}:** {v} *(nové)*")
        elif old["specs"][k] != v:
            out.append(f"🛠 **{k}:** {old['specs'][k]} → {v}")
    for k in old["specs"]:
        if k not in new["specs"]:
            out.append(f"🛠 **{k}** odstránené")
    for pid, t in new["photos"].items():
        if pid not in old["photos"]:
            out.append(f"📷 Nová fotka: [{t or pid}](https://imhd.sk/ba/galeria-media/{pid})")
    for n, t in new["comments"].items():
        if n not in old["comments"]:
            flag = "🚨 " if KEYWORDS.search(t) else ""
            out.append(f"{flag}💬 **Nový komentár #{n}**\n> {t[:700]}")
        elif old["comments"][n] != t:
            out.append(f"✏️ **Upravený komentár #{n}**\n> {t[:700]}")
    for n in old["comments"]:
        if n not in new["comments"]:
            out.append(f"🗑 Komentár #{n} bol odstránený")
    return out


# ----------------------------------------------------------------------------- imhd monitor
class ImhdMonitor:
    def __init__(self, session, db, notify):
        self.session, self.db, self.notify = session, db, notify
        self.pause_until = 0.0
        self.truncated = False
        self.deadline = 0
        self.baseline = meta_get(db, "imhd_baseline") != "1"
        self.stats = {"checked": 0, "changes": 0, "errors": 0}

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
        row = self.db.execute("SELECT state, missing FROM vehicles WHERE id=?", (vid,)).fetchone()
        now = time.time()

        if new is None:  # neexistuje
            if row is None:
                self.db.execute("INSERT INTO vehicles(id,state,missing,checked) VALUES(?,?,1,?)", (vid, None, now))
            elif row[1] == 0:
                self.db.execute("UPDATE vehicles SET missing=1, checked=? WHERE id=?", (now, vid))
                if not self.baseline:
                    old = json.loads(row[0]) if row[0] else {}
                    await self.notify(IMHD_CHANNEL_ID, f"{old.get('title', 'Vozidlo')} (ID {vid})",
                                      "⚠️ Stránka vozidla už neexistuje.", IMHD_URL.format(id=vid))
            else:
                self.db.execute("UPDATE vehicles SET checked=? WHERE id=?", (now, vid))
            return

        old = json.loads(row[0]) if row and row[0] else None
        if old is None:
            changes = ["🆕 **Nové vozidlo v databáze**\n" + "\n".join(f"{k}: {v}" for k, v in list(new["specs"].items())[:6])]
        else:
            changes = diff_vehicle(old, new)

        if changes or row is None or row[1] == 1:
            self.db.execute(
                "INSERT INTO vehicles(id,state,missing,checked) VALUES(?,?,0,?) "
                "ON CONFLICT(id) DO UPDATE SET state=excluded.state, missing=0, checked=excluded.checked",
                (vid, json.dumps(new, ensure_ascii=False), now))
        else:
            self.db.execute("UPDATE vehicles SET checked=? WHERE id=?", (now, vid))

        if changes and not self.baseline:
            self.stats["changes"] += 1
            await self.notify(IMHD_CHANNEL_ID, f"{new['title']} (ID {vid})", "\n\n".join(changes), IMHD_URL.format(id=vid))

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
        self.stats = {"checked": 0, "changes": 0, "errors": 0}
        self.truncated = False
        self.deadline = time.time() + IMHD_MAX_MINUTES * 60 if IMHD_MAX_MINUTES else 0
        recent_missing = {r[0] for r in self.db.execute(
            "SELECT id FROM vehicles WHERE missing=1 AND checked>?", (time.time() - IMHD_MISSING_RECHECK_H * 3600,))}
        q = asyncio.Queue()
        for i in range(IMHD_MIN_ID, IMHD_MAX_ID + 1):
            if i not in recent_missing:
                q.put_nowait(i)
        await asyncio.gather(*[self.worker(q) for _ in range(IMHD_CONCURRENCY)])
        self.db.commit()

    async def loop(self):
        while True:
            t0 = time.time()
            log.info("imhd: štart cyklu (%s–%s)%s", IMHD_MIN_ID, IMHD_MAX_ID, " [baseline]" if self.baseline else "")
            await self.run_cycle()
            took = time.time() - t0
            if self.baseline:
                self.baseline = False
                meta_set(self.db, "imhd_baseline", "1")
                n = self.db.execute("SELECT COUNT(*) FROM vehicles WHERE missing=0").fetchone()[0]
                await self.notify(IMHD_CHANNEL_ID, "imhd.sk monitor",
                                  f"✅ Základný stav načítaný: {n} vozidiel za {took / 60:.1f} min. Odteraz hlásim zmeny.")
            log.info("imhd: cyklus hotový za %.1f min, zmeny %s", took / 60, self.stats["changes"])
            await asyncio.sleep(max(0, IMHD_CYCLE_MIN * 60 - took))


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

    async def notify(channel_id, title, desc, url=None):
        embed = {"title": title[:256], "description": desc[:4000], "color": 0xE67E22}
        if url:
            embed["url"] = url
        async with lock:  # webhook limit ~30 správ/min
            for _ in range(5):
                try:
                    async with session.post(WEBHOOK_URL, json={"embeds": [embed]}) as r:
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


async def run_once():
    """Jeden prechod všetkého a koniec (pre GitHub Actions / cron)."""
    if not WEBHOOK_URL:
        raise SystemExit("Nastav DISCORD_WEBHOOK_URL")
    session = make_session()
    db = open_db()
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

        m = ImhdMonitor(session, db, notify)
        t0 = time.time()
        await m.run_cycle()
        if m.baseline and not m.truncated:
            meta_set(db, "imhd_baseline", "1")
            n = db.execute("SELECT COUNT(*) FROM vehicles WHERE missing=0").fetchone()[0]
            await notify(IMHD_CHANNEL_ID, "imhd.sk monitor",
                         f"✅ Základný stav načítaný: {n} vozidiel za {(time.time() - t0) / 60:.1f} min. Odteraz hlásim zmeny.")
        log.info("Hotovo za %.1f min (zmeny %s, chyby %s, prerušené %s)",
                 (time.time() - t0) / 60, m.stats["changes"], m.stats["errors"], m.truncated)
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

        async def notify(self, channel_id, title, desc, url=None):
            try:
                ch = self.get_channel(channel_id) or await self.fetch_channel(channel_id)
                embed = discord.Embed(title=title[:256], description=desc[:4000], url=url,
                                      colour=discord.Colour.orange())
                await ch.send(embed=embed)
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
    args = ap.parse_args()
    if args.test_id:
        asyncio.run(test_id(args.test_id))
    elif args.test_blob:
        asyncio.run(test_blob())
    elif args.once:
        asyncio.run(run_once())
    else:
        run_discord()
