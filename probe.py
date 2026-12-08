import html, re, sys, urllib.request
UA = "TestovanieBot-probe (hobby; kontakt qrmahba@gmail.com)"
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=25) as r:
            return r.status, r.headers.get("content-type"), r.read().decode("utf-8", "replace")
    except Exception as e:
        return "ERR", "", repr(e)
for u in ("https://opendata.bratislava.sk/page/openapi",
          "https://opendata.bratislava.sk/dataset/show/api-mhd-pristup",
          "https://www.mhdspoje.cz/dpb/?page=8"):
    st, ct, t = get(u)
    print("=" * 20, u, st, ct, len(t))
    body = re.sub(r"<style.*?</style>|<script.*?</script>", "", t, flags=re.S)
    txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body)))
    print(txt[:3000])
    print("LINKS:", sorted(set(re.findall(r'(?:href|src)="([^"]+)"', t)))[:40])
