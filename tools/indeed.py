#!/usr/bin/env python3
"""Indeed Argentina por el actor de Apify valig/indeed-jobs-scraper (Indeed bloquea el scraping directo).

Un pedido sincrono por busqueda (run-sync-get-dataset-items): devuelve los avisos con
titulo, empresa, ciudad, fecha y la DESCRIPCION completa. La descripcion se guarda en
un cache local (job_scraper/indeed_cache.json) porque la ficha de Indeed no se puede
leer despues sin el actor: detail() la sirve desde ahi para que el ranking funcione igual
que con Computrabajo.

Costo: ~USD 0,0001 por aviso + USD 0,001 por corrida del actor (la capa gratis de Apify lo cubre).

El token se lee de APIFY_TOKEN (entorno) o del .env del Personal Hub. Nunca va en el repo.

Uso (prueba manual):
  python3 tools/indeed.py search "power bi" --location "Buenos Aires" [--days 3] [--limit 20]
  python3 tools/indeed.py detail <url>
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "job_scraper" / "indeed_cache.json"
ACTOR = "valig~indeed-jobs-scraper"
ENDPOINT = "https://api.apify.com/v2/acts/%s/run-sync-get-dataset-items" % ACTOR
HUB_ENV = Path("/opt/personal-hub/.env")
CACHE_DAYS = 21
VALID_DAYS = (1, 3, 7, 14)  # los unicos valores que acepta el actor en datePosted


def offer_id(url):
    m = re.search(r"indeed\.com/(?:viewjob|rc/clk)\?(?:[^#]*&)?jk=([0-9a-f]{16})", url or "")
    return m.group(1) if m else None


def token():
    value = os.environ.get("APIFY_TOKEN")
    if value:
        return value
    try:
        for line in HUB_ENV.read_text(encoding="utf-8").splitlines():
            if line.startswith("APIFY_TOKEN="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    raise RuntimeError("falta APIFY_TOKEN (variable de entorno o %s)" % HUB_ENV)


def _load_cache():
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_cache(cache):
    oldest = (date.today() - timedelta(days=CACHE_DAYS)).isoformat()
    cache = {k: v for k, v in cache.items() if v.get("cached") >= oldest}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")


def _nearest_days(days):
    return str(next((d for d in VALID_DAYS if d >= days), VALID_DAYS[-1]))


def _run_actor(payload):
    req = urllib.request.Request(
        ENDPOINT + "?" + urllib.parse.urlencode({"token": token(), "format": "json", "clean": "true"}),
        data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        # el mensaje de Apify no incluye el token, pero igual no volcamos la URL
        raise RuntimeError("apify HTTP %d: %s" % (exc.code, exc.read().decode(errors="replace")[:200]))


def search(query, location="Argentina", days=3, limit=20, country="ar"):
    """Avisos de una busqueda, en el formato comun de los portales:
    id, url, title, company, location, date. Guarda la descripcion en el cache."""
    items = _run_actor({"country": country, "title": query, "location": location, "limit": limit,
                        "datePosted": _nearest_days(days)})
    cache, today, out = _load_cache(), date.today().isoformat(), []
    for it in items:
        jk = it.get("key") or offer_id(it.get("url"))
        if not jk or it.get("expired"):
            continue
        city = (it.get("location") or {}).get("city")
        employer = (it.get("employer") or {}).get("name")
        url = "https://ar.indeed.com/viewjob?jk=%s" % jk
        text = ((it.get("description") or {}).get("text")) or ""
        cache[jk] = {"title": it.get("title"), "company": employer, "location": city, "description": text,
                     "datePosted": (it.get("datePublished") or "")[:10], "apply_url": it.get("jobUrl"),
                     "language": it.get("language"), "cached": today}
        out.append({"id": "in:" + jk, "url": url, "title": it.get("title"), "company": employer,
                    "location": city or "Argentina", "date": (it.get("datePublished") or "")[:10] or None})
    _save_cache(cache)
    return out


def detail(url):
    """Mismo formato que computrabajo.detail, servido desde el cache del scrape.
    Si el aviso no esta (cache vencido o scrape de otra maquina) no se puede leer la ficha."""
    jk = offer_id(url)
    entry = _load_cache().get(jk or "")
    if not entry:
        raise RuntimeError("aviso de Indeed sin cache (%s): solo se puede leer el del dia del scrape" % url)
    return {"url": url, "title": entry["title"], "company": entry["company"], "location": entry["location"],
            "description": entry["description"], "datePosted": entry["datePosted"], "isActive": True}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--location", default="Argentina")
    s.add_argument("--days", type=int, default=3)
    s.add_argument("--limit", type=int, default=20)
    d = sub.add_parser("detail")
    d.add_argument("url")
    args = ap.parse_args()
    out = search(args.query, args.location, args.days, args.limit) if args.cmd == "search" else detail(args.url)
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
