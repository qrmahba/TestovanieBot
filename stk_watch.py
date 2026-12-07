"""Kontrola STK/TK vozidla na https://www.testek.sk/overenie-vozidla (spúšťa GitHub Actions každých 15 min).

Zadá VIN do formulára, prečíta "Posledná TK vykonaná dna" a "TK platná do". Prvé spustenie len zapíše stav
a mlčí; keď sa zmení aspoň jeden z dvoch údajov, pošle na Discord "Nová STK urobená".
Nič iné sa nerobí: jedna návšteva stránky = jedno overenie jedného VIN.

Použitie:  python stk_watch.py            (env: DISCORD_WEBHOOK_URL, STK_VIN, STK_STATE=stk_state.json)
           python stk_watch.py --dry-run  (nič nepošle ani nezapíše, len vypíše prečítané údaje)
Na GitHube sa zapíše výstup `changed=true`, ak sa stav zmenil (workflow ho vtedy uloží do cache)."""
import asyncio
import json
import os
import re
import sys
import urllib.request

URL = os.getenv("STK_URL", "https://www.testek.sk/overenie-vozidla")
STATE = os.getenv("STK_STATE", "stk_state.json")
DATE = r"(\d{1,2}\.\s?\d{1,2}\.\s?\d{4})"
RE_LAST = re.compile(r"Posledn[aá]\s+TK\s+vykonan[aá]\s+dna:\s*" + DATE, re.I)
RE_VALID = re.compile(r"TK\s+platn[aá]\s+do:\s*" + DATE, re.I)
WARN_AFTER = 8          # po tolkých po sebe idúcich chybách (8 x 15 min = 2 h) príde jedno upozornenie
BUTTON = re.compile(r"over|hľad|hlad|vyhľad|odosl|zobraz|skontrol|search|submit", re.I)


def clean(date):
    return re.sub(r"\s+", "", date)


def parse_values(text):
    """Z textu stránky vytiahne (posledná TK, platná do) alebo None, ak chýba niektorý údaj."""
    a, b = RE_LAST.search(text or ""), RE_VALID.search(text or "")
    return (clean(a[1]), clean(b[1])) if a and b else None


def load_state(path=STATE):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(state, path=STATE):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)


def decide(state, values):
    """-> (nový stav, správa alebo None, zmenilo sa to). Prvé zistenie správu nepošle."""
    new = {"last": values[0], "valid": values[1], "fails": 0}
    if "last" not in state:
        return new, None, True
    if (state["last"], state["valid"]) == values:
        return new, None, state.get("fails", 0) != 0
    msg = (f"✅ **Nová STK urobená!**\n"
           f"Posledná TK vykonaná dňa: {state['last']} → **{values[0]}**\n"
           f"TK platná do: {state['valid']} → **{values[1]}**")
    return new, msg, True


def post_discord(webhook, content):
    req = urllib.request.Request(webhook, data=json.dumps({"content": content}).encode(),
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "TestovanieBot-stk (soukromy hobby nastroj)"})
    urllib.request.urlopen(req, timeout=30).read()


async def frame_text(frame):
    """Viditeľný text rámca + hodnoty všetkých polí (výsledky bývajú v sivých, len na čítanie poliach)."""
    try:
        return await frame.evaluate(
            "() => document.body.innerText + '\\n' + "
            "Array.from(document.querySelectorAll('input,textarea')).map(e => e.value).join('\\n')")
    except Exception:
        return ""


async def find_vin_input(page):
    for frame in page.frames:
        for loc in (frame.get_by_placeholder(re.compile("vin", re.I)),
                    frame.get_by_label(re.compile("vin", re.I)),
                    frame.locator("input[name*=vin i], input[id*=vin i]"),
                    frame.locator("input[type=text]:not([readonly]):visible, input:not([type]):not([readonly]):visible")):
            try:
                if await loc.count():
                    return frame, loc.first
            except Exception:
                pass
    return None, None


async def dump_debug(page):
    """Do logu: adresy rámcov, text, polia a tlačidlá, aby bolo vidieť, čo stránka na GitHube naozaj ukázala."""
    print("--- DEBUG: adresa:", page.url, "| názov:", await page.title())
    for fr in page.frames:
        try:
            info = await fr.evaluate("""() => ({
              text: document.body.innerText.slice(0, 1500),
              inputs: Array.from(document.querySelectorAll('input,textarea,select')).map(e =>
                [e.tagName, e.type, e.name, e.id, e.placeholder, e.readOnly, (e.value || '').slice(0, 80)].join('|')),
              buttons: Array.from(document.querySelectorAll('button,[role=button],input[type=submit]')).map(e =>
                (e.innerText || e.value || '').trim().slice(0, 60))})""")
        except Exception as e:
            info = {"chyba": repr(e)}
        print("--- rámec:", fr.url)
        print(json.dumps(info, ensure_ascii=False, indent=1))


async def fetch_values(vin, debug_prefix="stk_debug"):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        try:
            # certifikát služby na porte 5006 býva chybný, preto ignore_https_errors
            page = await browser.new_page(locale="sk-SK", ignore_https_errors=True)
            page.on("requestfailed", lambda r: print("požiadavka zlyhala:", r.url[:150], r.failure))
            page.on("framenavigated", lambda f: print("rámec:", f.url[:150]))
            await page.goto(URL, wait_until="domcontentloaded", timeout=60000)
            try:
                await page.wait_for_load_state("networkidle", timeout=15000)
            except Exception:
                pass
            values = None
            try:   # cookie lišta môže zakrývať formulár
                await page.get_by_role("button", name=re.compile("Súhlasím", re.I)).click(timeout=5000)
            except Exception:
                pass
            for _ in range(20):   # formulár sa môže načítať dodatočne (iframe, websocket)
                frame, box = await find_vin_input(page)
                if box:
                    break
                await page.wait_for_timeout(1500)
            if box:
                await box.fill(vin)
                await box.press("Enter")
                button = frame.get_by_role("button", name=BUTTON)
                if await button.count():
                    try:
                        await button.first.click(timeout=5000)
                    except Exception:
                        pass
                for _ in range(30):
                    texts = [await frame_text(f) for f in page.frames]
                    values = parse_values("\n".join(texts))
                    if values:
                        break
                    await page.wait_for_timeout(1000)
            if not values:   # na kontrolu, čo stránka naozaj ukázala
                await dump_debug(page)
                with open(f"{debug_prefix}.txt", "w", encoding="utf-8") as f:
                    f.write("\n\n=====\n".join([await frame_text(fr) for fr in page.frames]))
                try:
                    with open(f"{debug_prefix}.html", "w", encoding="utf-8") as f:
                        f.write(await page.content())
                    await page.screenshot(path=f"{debug_prefix}.png", full_page=True)
                except Exception:
                    pass
            return values
        finally:
            await browser.close()


def set_output(**kv):
    path = os.getenv("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            for k, v in kv.items():
                f.write(f"{k}={v}\n")


async def main():
    dry = "--dry-run" in sys.argv
    vin = os.getenv("STK_VIN", "").strip()
    webhook = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
    if not vin:
        raise SystemExit("Chýba STK_VIN.")
    if not dry and not webhook:
        raise SystemExit("Chýba DISCORD_WEBHOOK_URL (alebo použi --dry-run).")
    state = load_state()
    try:
        values = await fetch_values(vin)
    except Exception as e:
        print(f"Chyba pri načítaní stránky: {e!r}")
        values = None
    if not values:
        fails = state.get("fails", 0) + 1
        print(f"Údaje sa nepodarilo prečítať ({fails}. pokus po sebe).")
        if not dry:
            state["fails"] = fails
            save_state(state)
            set_output(changed="true")
            if fails == WARN_AFTER:
                post_discord(webhook, f"⚠️ Kontrola STK sa nedarí už {fails}x po sebe (stránka testek.sk sa "
                                      f"nedá prečítať). Pozri beh v GitHub Actions (artifact stk-debug).")
        sys.exit(1)
    print(f"Posledná TK: {values[0]}, platná do: {values[1]}")
    new, msg, changed = decide(state, values)
    if dry:
        print("Nová správa:" if msg else "Bez zmeny / prvé zistenie.", msg or "")
        return
    if msg:
        post_discord(webhook, msg)
        print("Odoslané na Discord.")
    elif "last" not in state:
        print("Prvé spustenie: stav zapísaný, mlčím.")
    save_state(new)
    set_output(changed="true" if changed else "false")


if __name__ == "__main__":
    asyncio.run(main())
