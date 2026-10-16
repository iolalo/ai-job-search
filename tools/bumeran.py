#!/usr/bin/env python3
"""Bumeran Argentina por su sitemap publico de avisos (sin cuenta ni navegador).

La web y la API de Bumeran estan detras de Cloudflare y bloquean tanto a curl
como a un Chromium headless; las fichas son una SPA que no trae ni el titulo
en el HTML. Lo unico accesible es sitemap_avisos_bum.xml (declarado en su
robots.txt): todos los avisos activos, con el titulo y la empresa pegados en
el slug de la URL y un id numerico creciente. No hay descripcion, asi que estos
avisos no se rankean: van al resumen como lista filtrada por titulo.

Uso (prueba manual):
  python3 tools/bumeran.py [--grep "power bi"]
"""
import argparse
import json
import re
import sys
import urllib.request

SITEMAP = "https://www.bumeran.com.ar/sitemap_avisos_bum.xml"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36"
URL_RE = re.compile(r"https://www\.bumeran\.com\.ar/empleos/([^<\s]+)-(\d{6,})\.html")


def offer_id(url):
    m = re.search(r"bumeran\.com\.ar/empleos/(?:[^/?#]*-)?(\d{6,})\.html", url or "")
    return m.group(1) if m else None


def slug_text(slug):
    """'analista-de-bi-marketing-roagro-negocios-s.a.' -> 'analista de bi marketing roagro negocios s.a.'
    (titulo y empresa juntos: el slug no los separa)."""
    return re.sub(r"\s+", " ", slug.replace("-", " ")).strip()


def listing():
    req = urllib.request.Request(SITEMAP, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        xml = resp.read().decode("utf-8", errors="replace")
    out = []
    for slug, job_id in URL_RE.findall(xml):
        out.append({"id": job_id, "url": "https://www.bumeran.com.ar/empleos/%s-%s.html" % (slug, job_id),
                    "title": slug_text(slug), "company": None, "location": None, "date": None})
    out.sort(key=lambda r: int(r["id"]), reverse=True)  # el id crece con la fecha de publicacion
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--grep", help="filtrar por texto en el titulo")
    args = ap.parse_args()
    rows = listing()
    if args.grep:
        rows = [r for r in rows if args.grep.lower() in r["title"]]
    json.dump(rows, sys.stdout, ensure_ascii=False, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
