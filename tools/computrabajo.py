#!/usr/bin/env python3
"""Computrabajo Argentina sin cuenta ni navegador: HTML publico + JSON-LD.

Solo usa rutas que el robots.txt permite: el listado /trabajo-de-<query>
(sin los filtros pubdate/sal/by/etc., que estan bloqueados) y la ficha
/ofertas-de-trabajo/oferta-de-trabajo-de-...-<ID>, que trae un JobPosting
de schema.org con la descripcion completa.

Uso (prueba manual):
  python3 tools/computrabajo.py search "power bi" [--pages 1]
  python3 tools/computrabajo.py detail <url>
"""
import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date, timedelta

BASE = "https://ar.computrabajo.com"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36"
MONTHS = {m: i for i, m in enumerate(
    ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
     "noviembre", "diciembre"], 1)}


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "es-AR,es;q=0.9"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.geturl(), resp.read().decode("utf-8", errors="replace")


def _text(fragment):
    fragment = re.sub(r"<br\s*/?>", "\n", fragment or "")
    return re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def offer_id(url):
    m = re.search(r"-([0-9A-F]{32})(?:[#?]|$)", url or "")
    return m.group(1) if m else None


def relative_date(label, today=None):
    """'Hace 22 horas' / 'Ayer' / 'Hace 7 dias' / '8 de octubre' -> YYYY-MM-DD."""
    today = today or date.today()
    t = re.sub(r"\s+", " ", (label or "").lower()).strip()
    if "hora" in t or "minuto" in t or t == "hoy":
        return today.isoformat()
    if t == "ayer":
        return (today - timedelta(days=1)).isoformat()
    m = re.search(r"hace (\d+) d", t)
    if m:
        return (today - timedelta(days=int(m.group(1)))).isoformat()
    m = re.search(r"(\d{1,2}) de ([a-z]+)", t)
    if m and m.group(2) in MONTHS:
        d = date(today.year, MONTHS[m.group(2)], int(m.group(1)))
        return (d if d <= today else d.replace(year=today.year - 1)).isoformat()
    return None


def parse_listing(page):
    results = []
    for art in re.findall(r"<article[^>]*class=\"box_offer.*?</article>", page, re.S):
        link = re.search(r"<a[^>]*js-o-link[^>]*href=\"([^\"#]+)[^\"]*\"[^>]*>(.*?)</a>", art, re.S)
        if not link:
            continue
        company = re.search(r"<a[^>]*offer-grid-article-company-url[^>]*>(.*?)</a>", art, re.S)
        paras = re.findall(r"<p class=\"fs16 fc_base mt5\">(.*?)</p>", art, re.S)
        posted = re.search(r"<p class=\"fs13 fc_aux[^\"]*\">(.*?)</p>", art, re.S)
        modality = re.search(r"i_home_office\"></span>(.*?)</span>", art, re.S)
        url = BASE + link.group(1)
        results.append({
            "id": offer_id(url),
            "url": url,
            "title": _text(link.group(2)),
            "company": _text(company.group(1)) if company else None,
            "location": _text(paras[0]) if paras else None,
            "modality": _text(modality.group(1)) if modality else None,
            "date": relative_date(_text(posted.group(1))) if posted else None,
        })
    return results


def search(query, pages=1, pause=3):
    slug = re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")
    out = []
    for p in range(1, pages + 1):
        if p > 1:
            time.sleep(pause)
        url = "%s/trabajo-de-%s" % (BASE, slug) + ("?p=%d" % p if p > 1 else "")
        _, page = _get(url)
        found = parse_listing(page)
        out.extend(found)
        if not found:
            break
    return out


def detail(url):
    """Mismo formato que el detail de linkedin-search: title, company,
    location, employmentType, industries, description, isActive."""
    url = url.split("#")[0]
    try:
        final_url, page = _get(url)
    except urllib.error.HTTPError as exc:
        if exc.code in (404, 410):
            return {"url": url, "isActive": False}
        raise
    if offer_id(final_url) != offer_id(url):  # aviso dado de baja: redirige al listado
        return {"url": url, "isActive": False}
    for block in re.findall(r"<script[^>]*ld\+json[^>]*>(.*?)</script>", page, re.S):
        data = json.loads(block)
        for node in data.get("@graph", [data]):
            if node.get("@type") != "JobPosting":
                continue
            addr = (node.get("jobLocation") or {}).get("address") or {}
            valid = node.get("validThrough")
            return {
                "url": url,
                "title": node.get("title"),
                "company": (node.get("hiringOrganization") or {}).get("name"),
                "location": ", ".join(x for x in (addr.get("addressRegion"), addr.get("addressLocality"),
                                                  addr.get("addressCountry")) if x),
                "employmentType": node.get("employmentType"),
                "industries": node.get("industry"),
                "datePosted": node.get("datePosted"),
                "validThrough": valid,
                "description": _text(node.get("description")),
                "isActive": not (valid and valid < date.today().isoformat()),
            }
    # Avisos de empresa confidencial: la ficha no trae JobPosting pero si el
    # h1 y el bloque "Descripción de la oferta" en el HTML.
    title = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)
    desc = re.search(r"Descripción de la oferta</h2>(.*?)(?:<h2|<div[^>]*div-link=)", page, re.S)
    if title and desc and _text(desc.group(1)):
        head = re.search(r"<title>(.*?)</title>", page, re.S)
        place = _text(head.group(1)).rsplit(" - ", 1) if head else []
        return {
            "url": url,
            "title": _text(title.group(1)),
            "company": "Confidencial",
            "location": place[1] if len(place) == 2 else None,
            "description": _text(desc.group(1)),
            "isActive": True,
        }
    raise RuntimeError("la ficha no trae JobPosting (cambio el HTML?): %s" % url)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--pages", type=int, default=1)
    d = sub.add_parser("detail")
    d.add_argument("url")
    args = ap.parse_args()
    out = search(args.query, args.pages) if args.cmd == "search" else detail(args.url)
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
