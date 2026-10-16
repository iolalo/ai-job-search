#!/usr/bin/env python3
"""Scrape diario sin modelo: la parte mecanica de /scrape para correr por cron.

Busca en LinkedIn (CLI linkedin-search), Computrabajo (tools/computrabajo.py)
y Bumeran (tools/bumeran.py, solo titulos: queda "listed", no se rankea)
con las queries de tools/daily_scrape.json, una a la vez con pausa; descarta lo que ya esta en
seen_jobs.json o en las postulaciones del Personal Hub, clasifica por titulo
y guarda todo en seen_jobs.json con el mismo esquema que /scrape:
  high/medium -> status "new" (lo toma el ranking), low -> "skipped".

No juzga fit mas alla del titulo: eso es trabajo del ranking.

Uso:
  python3 tools/daily_scrape.py [--hub-url http://127.0.0.1:8001] [--dry-run]

Imprime un resumen JSON en stdout.
"""
import argparse
import json
import re
import subprocess
import sys
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import bumeran  # noqa: E402
import computrabajo  # noqa: E402
import followed  # noqa: E402
import job_key  # noqa: E402
import rank_state  # noqa: E402

CONFIG = ROOT / "tools" / "daily_scrape.json"
LINKEDIN_CLI = ROOT / ".agents" / "skills" / "linkedin-search" / "cli" / "src" / "cli.ts"


def linkedin_id(url):
    """Id estable del aviso: el numerico de LinkedIn, o el de Computrabajo /
    Bumeran con prefijo (ct:, bm:) para que no choquen entre portales."""
    m = re.search(r"currentJobId=(\d{6,})", url or "") or re.search(r"/jobs/view/(?:[^/?#]*-)?(\d{6,})", url or "")
    if m:
        return m.group(1)
    if "computrabajo." in (url or ""):
        ct = computrabajo.offer_id(url)
        return "ct:" + ct if ct else None
    bm = bumeran.offer_id(url)
    return "bm:" + bm if bm else None


def portal_of(url):
    """Portal por el dominio del aviso (para agrupar el ranking y el resumen)."""
    for portal in ("computrabajo", "bumeran"):
        if portal + "." in (url or ""):
            return portal
    return "linkedin"


def norm(text):
    return rank_state.norm(text or "")


def hub_applications(hub_url):
    """(ids de LinkedIn, pares empresa+puesto) de todas las postulaciones del
    Hub. Si el Hub no responde devuelve None: mejor cortar que presentar como
    nuevo algo a lo que ya te postulaste."""
    ids, pairs, offset = set(), set(), 0
    try:
        while True:
            url = "%s/api/job-applications?limit=100&offset=%d" % (hub_url.rstrip("/"), offset)
            with urllib.request.urlopen(url, timeout=15) as resp:
                page = json.loads(resp.read().decode())
            for item in page["items"]:
                job_id = linkedin_id(item.get("job_url"))
                if job_id:
                    ids.add(job_id)
                pairs.add((norm(item.get("company")), norm(item.get("role_title"))))
            offset += len(page["items"])
            if not page["items"] or offset >= page["total"]:
                return ids, pairs
    except Exception as exc:
        print("hub no disponible: %s" % exc, file=sys.stderr)
        return None


def search_linkedin(query, cfg):
    jobage = query.get("jobage_days", cfg["jobage_days"])
    results = []
    for page in range(1, query.get("pages", 1) + 1):
        if page > 1:
            time.sleep(cfg["pause_seconds"])
        cmd = ["bun", "run", str(LINKEDIN_CLI), "search", "-q", query["query"], "-l", query["location"],
               "--jobage", str(jobage), "--limit", str(cfg["per_query_limit"]), "--page", str(page),
               "--format", "json"]
        if query.get("remote"):
            cmd += ["--remote", query["remote"]]
        out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=120)
        if out.returncode != 0:
            raise RuntimeError(out.stderr.strip()[:300] or "exit %d" % out.returncode)
        found = json.loads(out.stdout).get("results", [])
        results.extend(found)
        if len(found) < 10:  # ultima pagina
            break
    return results


def search_followed_sweep(query, cfg):
    """Busqueda amplia ("datos", "analytics"...) que solo sirve para encontrar
    avisos en empresas que sigo: el resto se descarta en main()."""
    sweep = cfg["followed_sweep"]
    return search_linkedin(dict(query, jobage_days=sweep["jobage_days"], pages=sweep["pages"]), cfg)


def search_computrabajo(query, cfg):
    """El listado no se puede filtrar por fecha (robots bloquea pubdate=):
    se descarta aca lo mas viejo que max_age_days."""
    ct = cfg["computrabajo"]
    oldest = (date.today() - timedelta(days=ct["max_age_days"])).isoformat()
    return [r for r in computrabajo.search(query, ct["pages"], cfg["pause_seconds"])
            if not r.get("date") or r["date"] >= oldest]


def search_bumeran(_query, _cfg):
    """Un solo pedido: el sitemap trae todos los avisos activos."""
    return bumeran.listing()


def classify(title, cfg):
    t = (title or "").lower()
    if any(re.search(p, t) for p in cfg["title_exclude"]):
        return "low"
    if any(re.search(p, t) for p in cfg["title_high"]):
        return "high"
    if any(re.search(p, t) for p in cfg["title_medium"]):
        return "medium"
    return "low"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hub-url", default="http://127.0.0.1:8001")
    ap.add_argument("--config", type=Path, default=CONFIG)
    ap.add_argument("--state", type=Path, default=rank_state.STATE)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    applied = hub_applications(args.hub_url)
    if applied is None:
        sys.exit("No pude leer las postulaciones del Hub; no sigo para no duplicar.")
    applied_ids, applied_pairs = applied

    doc, seen = rank_state.load_state(args.state) if args.state.exists() else ({"seen": {}}, {})
    seen_urls = {e.get("url") for e in seen.values()}
    seen_ids = {linkedin_id(u) for u in seen_urls} - {None}
    seen_pairs = {(norm(e.get("company")), norm(e.get("title"))) for e in seen.values()}

    searches = [("linkedin-search", q, search_linkedin) for q in cfg["linkedin"]]
    searches += [("computrabajo", q, search_computrabajo) for q in cfg.get("computrabajo", {}).get("queries", [])]
    if cfg.get("bumeran", {}).get("enabled"):
        searches.append(("bumeran", None, search_bumeran))
    following = followed.followed_keys(args.hub_url)
    if following:
        searches += [("linkedin-sweep", q, search_followed_sweep) for q in cfg.get("followed_sweep", {}).get("queries", [])]
    pool, errors = {}, []
    for i, (portal, query, fn) in enumerate(searches):
        if i:
            time.sleep(cfg["pause_seconds"])
        try:
            for r in fn(query, cfg):
                r["followed"] = followed.is_followed(r.get("company"), following)
                if portal == "linkedin-sweep" and not r["followed"]:
                    continue
                r["portal"] = "linkedin-search" if portal == "linkedin-sweep" else portal
                pool.setdefault(linkedin_id(r["url"]) or r["url"], r)
        except Exception as exc:
            errors.append({"portal": portal, "query": query, "error": str(exc)})

    today = date.today().isoformat()
    summary = {"found": len(pool), "new": [], "skipped_low": 0, "already_seen": 0, "already_applied": 0,
               "followed_new": 0, "errors": errors}
    for r in pool.values():
        job_id = linkedin_id(r.get("url")) or r.get("id")
        pair = (norm(r.get("company")), norm(r.get("title")))
        if job_id in applied_ids or pair in applied_pairs:
            summary["already_applied"] += 1
            continue
        if r["url"] in seen_urls or job_id in seen_ids or pair in seen_pairs:
            summary["already_seen"] += 1
            continue
        fit = classify(r.get("title"), cfg)
        if r["portal"] == "bumeran" and fit not in cfg["bumeran"]["fits"]:
            fit = "low"  # sin descripcion no hay ranking que filtre el ruido: solo titulos claros
        # Bumeran no se rankea (no hay descripcion): queda "listed" para el resumen.
        status = "skipped" if fit == "low" else ("listed" if r["portal"] == "bumeran" else "new")
        key = job_key.make_key(r.get("company") or "", r.get("title") or "", r["url"])
        seen[key] = {
            "title": r.get("title"), "company": r.get("company"), "url": r["url"], "location": r.get("location"),
            "first_seen": today, "posted_date": (r.get("date") or "")[:10] or None, "deadline": None,
            "fit": fit, "status": status,
            "portal": r["portal"], "source": "cli", "followed": r["followed"],
        }
        if r["followed"] and fit != "low":
            summary["followed_new"] += 1
        seen_pairs.add(pair)
        if fit == "low":
            summary["skipped_low"] += 1
        else:
            summary["new"].append({"key": key, "fit": fit, "portal": r["portal"], "status": status, "title": r.get("title"),
                                   "company": r.get("company")})

    if not args.dry_run:
        doc["seen"] = seen
        rank_state.save_state(args.state, doc)
    json.dump(summary, sys.stdout, ensure_ascii=False, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
