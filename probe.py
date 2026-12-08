import re, urllib.request
UA = "TestovanieBot-probe (hobby; kontakt qrmahba@gmail.com)"
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except Exception as e:
        return "ERR", repr(e)
for u in ("https://www.mhdspoje.cz/jrw50/js/JRclass50.js", "https://www.mhdspoje.cz/dpb/?page=7"):
    st, t = get(u)
    print("=" * 20, u, st, len(t))
    if u.endswith(".js"):
        for m in re.finditer(r"(?i)[^\n;]{0,120}(\.php|ajax|XMLHttp|fetch\(|getJSON|json|vozid|vehicle|bus|xml)[^\n;]{0,160}", t):
            print("  >", m.group(0).strip()[:300])
            if m.start() > 400000: break
    else:
        print(re.sub(r"\s+", " ", t)[:1500])
