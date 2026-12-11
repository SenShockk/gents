"""Haalt Gentse nieuwsberichten op uit RSS/Atom-feeds en schrijft data/nieuws.json.
Enkel titel, korte samenvatting van de bron zelf en een link naar het originele artikel."""
import json, re, sys, html, urllib.request, datetime as dt
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "GentsLerenNieuws/1.0 (persoonlijk project)"
MAX_ITEMS, MAX_DAGEN, MAX_SAMENV = 80, 30, 320

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=25).read()

def schoon(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()

def kort(s, n=MAX_SAMENV):
    if len(s) <= n: return s
    s = s[:n]
    p = max(s.rfind(". "), s.rfind("! "), s.rfind("? "))
    return s[:p + 1] if p > 120 else s[:s.rfind(" ")] + "…"

def tag(e): return e.tag.split("}")[-1]
def kind(e, name):
    for c in e:
        if tag(c) == name: return c
    return None
def tekst(e, name):
    c = kind(e, name); return (c.text or "").strip() if c is not None else ""

def datum(s):
    if not s: return None
    try:
        d = parsedate_to_datetime(s)
    except Exception:
        try: d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception: return None
    if d.tzinfo is None: d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone(dt.timezone.utc)

def parse(data, bron):
    root = ET.fromstring(data)
    out = []
    for e in root.iter():
        if tag(e) not in ("item", "entry"): continue
        titel = schoon(tekst(e, "title"))
        link = tekst(e, "link")
        if not link:
            l = kind(e, "link"); link = (l.get("href") if l is not None else "") or ""
        d = datum(tekst(e, "pubDate") or tekst(e, "published") or tekst(e, "updated"))
        samen = kort(schoon(tekst(e, "description") or tekst(e, "summary")))
        s = kind(e, "source")
        b = schoon(s.text) if s is not None and s.text else bron
        if titel.endswith(" - " + b): titel = titel[: -len(b) - 3].strip()
        norm = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
        if samen and (norm(samen).startswith(norm(titel)[:25]) or len(samen) < 25): samen = ""
        if titel and link:
            out.append({"t": titel, "u": link, "b": b, "d": d.isoformat() if d else None, "s": samen})
    return out

STOP = set("de het een van voor met naar bij door over uit aan als dat die dit zijn wordt worden heeft hebben meer maar ook niet nog tot dan wel nieuwe nieuw gent gentse gentenaars".split())

def kern(t):
    return {w for w in re.findall(r"[a-zà-ÿ0-9]{4,}", t.lower()) if w not in STOP}

def dubbel(a, b):
    ka, kb = kern(a["t"]), kern(b["t"])
    if not ka or not kb: return False
    if a.get("d") and b.get("d"):
        if abs(dt.datetime.fromisoformat(a["d"]).timestamp() - dt.datetime.fromisoformat(b["d"]).timestamp()) > 3 * 86400: return False
    gem = len(ka & kb)
    if gem >= 2 and min(len(ka), len(kb)) >= 3 and gem / min(len(ka), len(kb)) >= 0.6: return True
    from difflib import SequenceMatcher
    return SequenceMatcher(None, a["t"].lower(), b["t"].lower()).ratio() > 0.85

def ontdubbel(lijst):
    """Zelfde verhaal van meerdere bronnen: houd er één over (liefst met samenvatting, dan de recentste)."""
    beste, uit = sorted(lijst, key=lambda i: (not i["s"], -(dt.datetime.fromisoformat(i["d"]).timestamp() if i["d"] else 0))), []
    for i in beste:
        if not any(dubbel(i, j) for j in uit): uit.append(i)
    return uit

def main():
    cfg = json.loads((ROOT / "scripts" / "nieuwsbronnen.json").read_text(encoding="utf-8"))
    if isinstance(cfg, list): cfg = {"bronnen": cfg}
    bronnen = cfg["bronnen"]
    verplicht = [re.compile(x, re.I) for x in cfg.get("verplicht", [])]
    uitsluiten = [re.compile(x, re.I) for x in cfg.get("uitsluiten", [])]
    pad = ROOT / "data" / "nieuws.json"
    oud = json.loads(pad.read_text(encoding="utf-8")) if pad.exists() else {"items": []}
    items = {i["u"]: i for i in oud.get("items", [])}
    gelukt = 0
    for b in bronnen:
        if not b.get("aan"): continue
        try:
            nieuw = parse(get(b["url"]), b["naam"])
        except Exception as ex:
            print(f"FOUT  {b['naam']}: {ex}"); continue
        tekst_ = lambda i: i["t"] + " " + i["s"]
        voor = len(nieuw)
        nieuw = [i for i in nieuw if (not verplicht or any(r.search(tekst_(i)) for r in verplicht)) and not any(r.search(tekst_(i)) for r in uitsluiten)]
        print(f"      {voor - len(nieuw)} berichten weggefilterd (niet over Gent, of roddel/drama)")
        for i in nieuw: items[i["u"]] = i
        gelukt += 1
        print(f"OK    {b['naam']}: {len(nieuw)} berichten")
    if not gelukt:
        print("Geen enkele bron werkte, nieuws.json blijft ongewijzigd."); return
    nu = dt.datetime.now(dt.timezone.utc)
    grens = (nu - dt.timedelta(days=MAX_DAGEN)).isoformat()
    lijst = [i for i in items.values() if (i["d"] or nu.isoformat()) >= grens]
    lijst = ontdubbel(lijst)
    lijst.sort(key=lambda i: i["d"] or "", reverse=True)
    pad.write_text(json.dumps({"updated": nu.isoformat(), "items": lijst[:MAX_ITEMS]}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(lijst[:MAX_ITEMS])} berichten opgeslagen.")

if __name__ == "__main__":
    main()
