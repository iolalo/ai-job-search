#!/usr/bin/env python3
"""Manda al Personal Hub los avisos rankeados (y los de Bumeran listados) para
la pagina Avisos.

Lee seen_jobs.json, se queda con lo rankeado o listado en los ultimos --days
dias y lo carga con POST /ingest/recommendations (alta o actualizacion por la
clave de seen_jobs). El Hub filtra por puntaje y deduce si me postule o lo
rechace; aca va todo. El token es el INGEST_TOKEN del .env del Hub.

Uso:
  python3 tools/push_recommendations.py [--days 14] [--dry-run]
"""
import argparse
import json
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rank_state  # noqa: E402
from daily_digest import HUB_ENV, read_env  # noqa: E402

RANKED = ("ranked", "sent", "applied")


def payload(seen, days):
    since = (date.today() - timedelta(days=days)).isoformat()
    jobs = []
    for key, e in seen.items():
        scored = e.get("rank_score") is not None and e.get("status") in RANKED
        bumeran = e.get("portal") == "bumeran" and e.get("status") in ("listed", "sent")
        if not (scored or bumeran) or (e.get("first_seen") or "") < since:
            continue
        jobs.append({
            "seen_key": key, "url": e["url"], "company": e.get("company"), "title": e.get("title") or "(sin título)",
            "portal": e.get("portal") or "otros", "location": e.get("location"),
            "posted_date": (e.get("posted_date") or "")[:10] or None,
            "score": e.get("rank_score"), "verdict": e.get("rank_verdict"),
            "location_verdict": e.get("location_verdict"), "language_gate": e.get("language_gate"),
            "language_note": e.get("language_note"), "strengths": e.get("strengths") or [],
            "gaps": e.get("gaps") or [], "followed": bool(e.get("followed")), "promoted_by": e.get("promoted_by"),
            "found_on": e["first_seen"], "ranked_on": (e.get("rank_date") or "")[:10] or None,
        })
    return jobs


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--ingest-url", default="http://127.0.0.1:8002/ingest/recommendations")
    ap.add_argument("--state", type=Path, default=rank_state.STATE)
    ap.add_argument("--env", type=Path, default=HUB_ENV)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    _, seen = rank_state.load_state(args.state)
    jobs = payload(seen, args.days)
    if args.dry_run or not jobs:
        print(json.dumps({"jobs": len(jobs), "sample": jobs[:2]}, ensure_ascii=False, indent=1))
        return 0
    req = urllib.request.Request(args.ingest_url, data=json.dumps(jobs).encode(), headers={
        "Content-Type": "application/json", "X-Sync-Token": read_env(args.env)["INGEST_TOKEN"]})
    with urllib.request.urlopen(req, timeout=60) as resp:
        print(resp.read().decode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
