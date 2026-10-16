#!/usr/bin/env python3
"""Avisos leidos directo de la pagina de cada empresa que sigo en LinkedIn.

Sin cuenta: usa dos endpoints publicos de la busqueda de empleos de LinkedIn.
- resolve: nombre -> id de empresa (typeahead). Solo se acepta un resultado cuyo
  nombre normalizado (followed.company_key) coincide exacto; si no, queda ""
  (dudosa, no se reintenta) y se informa. Los ids se guardan en el Hub.
- scan: todos los avisos publicados por esas empresas (filtro f_C, varias por
  consulta) en los ultimos N dias. Sin filtrar por palabra: el rubro lo decide
  despues la clasificacion por titulo y el ranking.

Volumen bajo a proposito (LinkedIn ToS): pausa entre pedidos y corte ante 429.

Uso (prueba manual en el server):
  python3 tools/company_jobs.py resolve [--limit 50]
  python3 tools/company_jobs.py scan [--days 7] [--dry-run]
"""
import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import followed  # noqa: E402

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36"
TYPEAHEAD = "https://www.linkedin.com/jobs-guest/api/typeaheadHits?typeaheadType=COMPANY&query=%s"
SEARCH = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?%s"
PAGE_SIZE = 10


class RateLimited(RuntimeError):
    pass


def _get(url, retries=2):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "es-AR,es;q=0.9"})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                if attempt == retries:
                    raise RateLimited("LinkedIn devolvio 429 (demasiados pedidos)")
                time.sleep(30 * (attempt + 1))
                continue
            if exc.code == 400 and "seeMoreJobPostings" in url:
                return ""  # pagina fuera de rango: no hay mas avisos
            raise


def _text(fragment):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment or ""))).strip()


# --- resolve -----------------------------------------------------------------

def match_company(name, hits):
    """(id, nombre en LinkedIn) del hit cuyo nombre normalizado coincide
    exacto con el nuestro, o ("", None)."""
    key = followed.company_key(name)
    for hit in hits:
        if hit.get("type") == "COMPANY" and followed.company_key(hit.get("displayName")) == key:
            return str(hit["id"]), hit.get("displayName")
    return "", None


def resolve(companies, pause=1.5, limit=None, on_batch=None, batch=25):
    """Resuelve las que todavia no tienen id. Devuelve filas para el Hub.
    on_batch(filas) se llama cada `batch` empresas (y al final), para guardar
    sobre la marcha: si se corta, la proxima corrida sigue donde quedo."""
    pending = [c for c in companies if c.get("linkedin_company_id") is None][:limit]
    rows, flushed = [], 0
    for i, c in enumerate(pending):
        if i:
            time.sleep(pause)
        try:
            hits = json.loads(_get(TYPEAHEAD % urllib.parse.quote(c["name"])) or "[]")
        except RateLimited:
            print("429 al resolver: sigo en la proxima corrida (%d de %d hechas)" % (i, len(pending)), file=sys.stderr)
            break
        except Exception as exc:
            print("no pude resolver %r: %s" % (c["name"], exc), file=sys.stderr)
            continue
        company_id, linkedin_name = match_company(c["name"], hits)
        rows.append({"company_key": c["company_key"], "linkedin_company_id": company_id, "linkedin_name": linkedin_name})
        if on_batch and len(rows) - flushed >= batch:
            on_batch(rows[flushed:])
            flushed = len(rows)
            print("resueltas %d de %d" % (len(rows), len(pending)), file=sys.stderr, flush=True)
    if on_batch and len(rows) > flushed:
        on_batch(rows[flushed:])
    return rows


# --- scan --------------------------------------------------------------------

def parse_cards(page):
    out = []
    for card in re.split(r'(?=<div[^>]+data-entity-urn="urn:li:jobPosting:)', page)[1:]:
        job_id = re.search(r'urn:li:jobPosting:(\d+)', card)
        title = re.search(r'base-search-card__title[^>]*>(.*?)</h3>', card, re.S)
        company = re.search(r'base-search-card__subtitle[^>]*>(.*?)</h4>', card, re.S)
        location = re.search(r'job-search-card__location[^>]*>(.*?)</span>', card, re.S)
        posted = re.search(r'<time[^>]+datetime="([\d-]+)"', card)
        if not (job_id and title):
            continue
        out.append({
            "id": job_id.group(1),
            "url": "https://www.linkedin.com/jobs/view/%s" % job_id.group(1),
            "title": _text(title.group(1)),
            "company": _text(company.group(1)) if company else None,
            "location": _text(location.group(1)) if location else None,
            "date": posted.group(1) if posted else None,
        })
    return out


def scan(company_ids, days=7, batch=25, max_pages=5, location="Argentina", pause=3, max_requests=300):
    """Avisos de los ultimos `days` dias de esas empresas, de a `batch` por consulta.

    Si una tanda llena las `max_pages` paginas, una empresa grande (Adecco,
    Accenture) puede estar tapando a las demas: la tanda se parte en dos y se
    vuelve a leer cada mitad. Una empresa sola que llena el tope queda cortada
    ahi. `max_requests` es el techo de pedidos de toda la corrida."""
    results, seen, state = [], set(), {"requests": 0, "truncated": [], "capped": False}

    def read(ids):
        cards = []
        for page in range(max_pages):
            if state["requests"] >= max_requests:
                state["capped"] = True
                return cards, False
            if state["requests"]:
                time.sleep(pause)
            params = urllib.parse.urlencode({"location": location, "f_C": ",".join(ids),
                                             "f_TPR": "r%d" % (days * 86400), "start": page * PAGE_SIZE})
            state["requests"] += 1
            found = parse_cards(_get(SEARCH % params))
            cards.extend(found)
            if len(found) < PAGE_SIZE:
                return cards, True
        return cards, False  # lleno el tope: puede haber mas

    pending = [company_ids[i:i + batch] for i in range(0, len(company_ids), batch)]
    while pending and not state["capped"]:
        ids = pending.pop(0)
        cards, complete = read(ids)
        if not complete and len(ids) > 1 and not state["capped"]:
            mid = len(ids) // 2
            pending[:0] = [ids[:mid], ids[mid:]]
            continue
        if not complete and len(ids) == 1:
            state["truncated"].append(ids[0])
        for c in cards:
            if c["id"] not in seen:
                seen.add(c["id"])
                results.append(c)
    if state["truncated"]:
        print("scan: %d empresas llenan solas el tope de paginas (se leyeron sus %d avisos mas nuevos)"
              % (len(state["truncated"]), max_pages * PAGE_SIZE), file=sys.stderr)
    if state["capped"]:
        print("scan: llegue al techo de %d pedidos; quedan %d tandas sin leer" % (max_requests, len(pending)),
              file=sys.stderr)
    return results, state["requests"]


# --- CLI ---------------------------------------------------------------------

def _hub_companies(hub_url):
    with urllib.request.urlopen("%s/api/followed-companies" % hub_url.rstrip("/"), timeout=15) as resp:
        return json.loads(resp.read().decode())


def push_ids(rows, ingest_url, token):
    for start in range(0, len(rows), 100):
        req = urllib.request.Request(ingest_url, data=json.dumps(rows[start:start + 100]).encode(),
                                     headers={"Content-Type": "application/json", "X-Sync-Token": token})
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp.read()


def main():
    from daily_digest import HUB_ENV, read_env

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["resolve", "scan"])
    ap.add_argument("--hub-url", default="http://127.0.0.1:8001")
    ap.add_argument("--ingest-url", default="http://127.0.0.1:8002/ingest/followed-companies/ids")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    companies = _hub_companies(args.hub_url)
    if args.cmd == "resolve":
        token = read_env(HUB_ENV)["INGEST_TOKEN"]
        save = None if args.dry_run else (lambda chunk: push_ids(chunk, args.ingest_url, token))
        rows = resolve(companies, limit=args.limit, on_batch=save)
        found = [r for r in rows if r["linkedin_company_id"]]
        print(json.dumps({"resolved": len(found), "no_match": [r["company_key"] for r in rows
                                                               if not r["linkedin_company_id"]]},
                         ensure_ascii=False, indent=1))
    else:
        ids = [c["linkedin_company_id"] for c in companies if c.get("linkedin_company_id")]
        jobs, requests = scan(ids, days=args.days)
        print(json.dumps({"companies": len(ids), "requests": requests, "jobs": len(jobs), "sample": jobs[:5]},
                         ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
