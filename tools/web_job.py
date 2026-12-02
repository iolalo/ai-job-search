#!/usr/bin/env python3
"""Ficha de un aviso en cualquier sitio (Lever, Teamtailor, Eightfold, startup.jobs...):
los que no son LinkedIn ni Computrabajo, por ejemplo los que trae freehire.

Lee el JobPosting de schema.org (JSON-LD), que la mayoria de los ATS publica.
Si la pagina no lo trae, devuelve el texto visible: alcanza para puntuar.
Mismo formato que el detail de linkedin-search.

Uso (prueba manual):
  python3 tools/web_job.py <url>
"""
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import date

from computrabajo import UA, _text

MIN_TEXT_CHARS = 400  # menos que esto no es un aviso (pagina vacia, armada con JS)


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "es-AR,es;q=0.9,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _nodes(data):
    """Todos los objetos de un bloque JSON-LD (lista, @graph o suelto)."""
    if isinstance(data, list):
        for d in data:
            yield from _nodes(d)
    elif isinstance(data, dict):
        yield data
        yield from _nodes(data.get("@graph") or [])


def _is_job(node):
    t = node.get("@type")
    return t == "JobPosting" or (isinstance(t, list) and "JobPosting" in t)


def _location(node):
    places = node.get("jobLocation") or []
    parts = []
    for place in places if isinstance(places, list) else [places]:
        addr = (place or {}).get("address") or {}
        if isinstance(addr, str):
            parts.append(addr)
        else:
            parts.append(", ".join(x for x in (addr.get("addressLocality"), addr.get("addressRegion"),
                                               (addr.get("addressCountry") or {}).get("name")
                                               if isinstance(addr.get("addressCountry"), dict)
                                               else addr.get("addressCountry")) if x))
    if node.get("jobLocationType") == "TELECOMMUTE":
        parts.append("Remoto")
    return " | ".join(p for p in parts if p) or None


def parse(page, url):
    for block in re.findall(r"<script[^>]*ld\+json[^>]*>(.*?)</script>", page, re.S):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        for node in _nodes(data):
            if not _is_job(node):
                continue
            org = node.get("hiringOrganization")
            valid = node.get("validThrough")
            return {
                "url": url,
                "title": _text(node.get("title")),
                "company": org.get("name") if isinstance(org, dict) else org,
                "location": _location(node),
                "employmentType": node.get("employmentType"),
                "industries": node.get("industry"),
                "datePosted": node.get("datePosted"),
                "validThrough": valid,
                "description": _text(node.get("description")),
                "isActive": not (valid and str(valid)[:10] < date.today().isoformat()),
            }
    body = re.sub(r"(?s)<(script|style|noscript|svg|head)[^>]*>.*?</\1>", " ", page)
    text = re.sub(r"\n\s*\n+", "\n", _text(body))
    if len(text) < MIN_TEXT_CHARS:
        raise RuntimeError("la pagina no trae el aviso (sin JobPosting ni texto): %s" % url)
    title = re.search(r"<title>(.*?)</title>", page, re.S)
    return {"url": url, "title": _text(title.group(1)) if title else None, "description": text, "isActive": True}


def detail(url):
    try:
        page = _get(url)
    except urllib.error.HTTPError as exc:
        if exc.code in (404, 410):
            return {"url": url, "isActive": False}
        raise
    return parse(page, url)


if __name__ == "__main__":
    json.dump(detail(sys.argv[1]), sys.stdout, ensure_ascii=False, indent=1)
