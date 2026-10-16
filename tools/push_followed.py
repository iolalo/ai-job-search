#!/usr/bin/env python3
"""Manda al Personal Hub los avisos rankeados de empresas que sigo en LinkedIn.

Lee seen_jobs.json, se queda con los rankeados en los ultimos --days dias
cuya empresa esta en /api/followed-companies, y los carga con
POST /ingest/followed-jobs (alta o actualizacion por URL). El token es el
INGEST_TOKEN del .env del Hub, el mismo que usa la entrada por red.

Uso:
  python3 tools/push_followed.py [--days 45] [--dry-run]
"""
import argparse
import json
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import followed  # noqa: E402
import rank_state  # noqa: E402
from daily_digest import HUB_ENV, read_env  # noqa: E402
from daily_scrape import portal_of  # noqa: E402

RANKED = ("ranked", "sent", "applied")


def payload(seen, keys, days):
    since = (date.today() - timedelta(days=days)).isoformat()
    jobs = []
    for e in seen.values():
        if e.get("status") not in RANKED or e.get("rank_score") is None:
            continue
        if (e.get("rank_date") or "") < since or not followed.is_followed(e.get("company"), keys):
            continue
        jobs.append({
            "url": e["url"], "company": e["company"], "title": e.get("title") or "", "portal": portal_of(e["url"]),
            "location": e.get("location"), "posted_date": e.get("posted_date"), "score": e["rank_score"],
            "verdict": e.get("rank_verdict"), "location_verdict": e.get("location_verdict"),
            "language_gate": e.get("language_gate"), "language_note": e.get("language_note"),
            "strengths": e.get("strengths") or [], "gaps": e.get("gaps") or [],
            "ranked_at": e.get("rank_date"),
        })
    return jobs


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", type=int, default=45)
    ap.add_argument("--hub-url", default="http://127.0.0.1:8001")
    ap.add_argument("--ingest-url", default="http://127.0.0.1:8002/ingest/followed-jobs")
    ap.add_argument("--state", type=Path, default=rank_state.STATE)
    ap.add_argument("--env", type=Path, default=HUB_ENV)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    keys = followed.followed_keys(args.hub_url)
    if not keys:
        sys.exit("No pude leer las empresas seguidas del Hub.")
    _, seen = rank_state.load_state(args.state)
    jobs = payload(seen, keys, args.days)
    if args.dry_run or not jobs:
        print(json.dumps({"jobs": len(jobs), "sample": jobs[:3]}, ensure_ascii=False, indent=1))
        return 0
    req = urllib.request.Request(args.ingest_url, data=json.dumps(jobs).encode(), headers={
        "Content-Type": "application/json", "X-Sync-Token": read_env(args.env)["INGEST_TOKEN"]})
    with urllib.request.urlopen(req, timeout=30) as resp:
        print(resp.read().decode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
