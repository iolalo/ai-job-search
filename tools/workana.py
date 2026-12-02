#!/usr/bin/env python3
"""Workana (proyectos freelance) sin cuenta ni navegador: JSON embebido en el listado publico.

Usa solo /jobs?language=es&query=..., que el robots.txt de Workana permite
(bloquea /api/, /login, /dashboard, etc.). El listado es un componente Vue y
trae los resultados en el atributo :results-initials.

A diferencia de los otros portales esto no es empleo sino proyectos: cada
uno es un posible cliente. Por eso va aparte del ranking de empleo (no se
puntua con la rubrica de CV) y tiene su propio estado y resumen de Telegram.

Uso:
  python3 tools/workana.py search "power bi" [--pages 2]      # JSON a stdout
  python3 tools/workana.py run [--dry-run] [--send]           # busca todas las queries, filtra, dedupe
"""
import argparse
import html
import json
import re
import sys
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://www.workana.com"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36"
STATE = ROOT / "job_scraper" / "workana_seen.json"

QUERIES = ["power bi", "business intelligence", "dashboard", "tablero de control", "reportes power bi", "tableau"]
# Workana busca difuso (una query de "power bi" trae marketing y apps): se exige senal de BI.
# Senal fuerte: nombra una herramienta o disciplina de BI. Alcanza en el titulo o en los skills.
STRONG = [r"power ?bi", r"business intelligence", r"\bbi\b", r"\bdax\b", r"looker", r"tableau", r"data studio",
          r"inteligencia de negocio", r"data warehouse", r"qlik"]
# Senal debil: palabras genericas (un "tablero de control" puede ser electrico). Solo cuentan en el
# titulo y con contexto de datos.
WEAK_TITLE = [r"dashboard", r"tablero", r"reporte", r"indicadores", r"\bkpi"]
DATA_CONTEXT = [r"datos", r"\bdata\b", r"excel", r"\bsql\b", r"ventas", r"gesti[oó]n", r"anal[ií]tic", r"m[eé]trica", r"kpi",
                r"financier"]
EXCLUDE_PATTERNS = [r"traduc", r"dise[nñ]o gr[aá]fico", r"\blogo\b", r"community manager", r"wordpress",
                    r"el[eé]ctric", r"motores",
                    r"\btutor", r"\bclases?\b", r"profesor", r"\bcurso\b"]
# Con mas skills que esto, "Power BI" suele ser relleno: pide la senal en el titulo.
MAX_SKILLS_FOR_SKILL_MATCH = 8
# Ruido que la senal de BI sola no ve: un "dashboard" dentro de una plataforma web, proyectos ya
# saturados de propuestas (ganarlos es una lotería) y presupuestos que no pagan el trabajo.
WEB_STACK = [r"\bphp\b", r"\bhtml", r"\bcss\b", r"javascript", r"laravel", r"\breact", r"wordpress", r"mysql", r"\bnode"]
MAX_BIDS = 40
MIN_BUDGET_USD = 100  # tope del rango de presupuesto: "Menos de USD 50" y similares quedan afuera


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "es-AR,es;q=0.9"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _text(fragment):
    fragment = re.sub(r"<br\s*/?>", "\n", fragment or "")
    return re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def _full_title(fragment):
    m = re.search(r'<span title="([^"]*)"', fragment or "")
    return html.unescape(m.group(1)) if m else _text(fragment)


def age_days(label):
    """'Hace 5 horas' / 'Hace 2 dias' / 'Hace 3 semanas' / 'Hace 1 mes' -> dias (None si no se entiende)."""
    t = (label or "").lower()
    m = re.search(r"hace (\d+|un|una)\s*(minuto|hora|d[ií]a|semana|mes|a[nñ]o)", t)
    if not m:
        return None
    n = 1 if m.group(1) in ("un", "una") else int(m.group(1))
    unit = m.group(2)
    if unit in ("minuto", "hora"):
        return 0
    return n * (1 if unit.startswith("d") else 7 if unit == "semana" else 30 if unit == "mes" else 365)


def parse_listing(page):
    m = re.search(r":results-initials='([^']*)'", page)
    if not m:
        return [], 0
    data = json.loads(html.unescape(m.group(1)))
    out = []
    for r in data.get("results", []):
        slug = r.get("slug")
        if not slug:
            continue
        country = re.search(r'class="country-name"[^>]*><a[^>]*>(.*?)</a>', r.get("country") or "", re.S)
        bids = re.search(r"(\d+)", r.get("totalBids") or "")
        out.append({
            "id": "wk:" + slug,
            "url": "%s/job/%s" % (BASE, slug),
            "title": _full_title(r.get("title")),
            "client": r.get("authorName"),
            "country": _text(country.group(1)) if country else None,
            "budget": _text(r.get("budget")),
            "bids": int(bids.group(1)) if bids else None,
            "posted": r.get("postedDate"),
            "age_days": age_days(r.get("postedDate")),
            "skills": [s.get("anchorText") for s in r.get("skills") or []],
            "description": _text(r.get("description")),
        })
    return out, data.get("pagination", {}).get("pages", 1)


def search(query, pages=1, pause=3):
    results, total_pages = [], 1
    for page in range(1, pages + 1):
        if page > 1:
            if page > total_pages:
                break
            time.sleep(pause)
        url = "%s/jobs?language=es&query=%s&page=%d" % (BASE, urllib.request.quote(query), page)
        rows, total_pages = parse_listing(_get(url))
        results.extend(rows)
        if not rows:
            break
    return results


def is_bi(r):
    """Senal de BI en titulo, skills o descripcion, y nada de ruido evidente."""
    title = r["title"].lower()
    if any(re.search(p, title) for p in EXCLUDE_PATTERNS):
        return False
    if any(re.search(p, title) for p in STRONG):
        return True
    skills = " ".join(r["skills"]).lower()
    if len(r["skills"]) <= MAX_SKILLS_FOR_SKILL_MATCH and any(re.search(p, skills) for p in STRONG):
        return True
    if any(re.search(p, title) for p in WEAK_TITLE):
        return any(re.search(p, " ".join([title, skills, r["description"].lower()])) for p in DATA_CONTEXT)
    return False


def budget_upper_usd(budget):
    """Tope del presupuesto en USD ("USD 50 - 100" -> 100, "Menos de USD 50" -> 50).
    None si no se puede saber (otra moneda, "Mas de ...", texto libre): ahi no se filtra."""
    text = (budget or "").lower()
    if "usd" not in text or re.search(r"m[aá]s de", text):
        return None
    nums = [int(n.replace(".", "").replace(",", "")) for n in re.findall(r"\d[\d.,]*", text)]
    return max(nums) if nums else None


def web_dev(r):
    """Pide desarrollo web y solo cuela por la palabra "dashboard": sin senal fuerte de BI."""
    title = r["title"].lower()
    skills = " ".join(r["skills"]).lower()
    if any(re.search(p, title) or re.search(p, skills) for p in STRONG):
        return False
    return sum(1 for p in WEB_STACK if re.search(p, skills)) >= 2


def skip_reason(r, max_bids=MAX_BIDS, min_budget=MIN_BUDGET_USD):
    if web_dev(r):
        return "desarrollo web"
    if max_bids and r["bids"] is not None and r["bids"] > max_bids:
        return "mas de %d propuestas" % max_bids
    upper = budget_upper_usd(r["budget"])
    if min_budget and upper is not None and upper < min_budget:
        return "presupuesto bajo"
    return None


def load_state(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def run(args):
    seen = load_state(args.state)
    pool = {}
    for i, q in enumerate(args.queries):
        if i:
            time.sleep(args.pause)
        try:
            for r in search(q, args.pages, args.pause):
                pool.setdefault(r["id"], r)
        except Exception as exc:
            print("workana %r: %s" % (q, exc), file=sys.stderr)
    fresh, dropped = [], {}
    for r in pool.values():
        if r["id"] in seen or not is_bi(r):
            continue
        if r["age_days"] is not None and r["age_days"] > args.max_age:
            continue
        reason = skip_reason(r, getattr(args, "max_bids", MAX_BIDS), getattr(args, "min_budget", MIN_BUDGET_USD))
        if reason:
            dropped[reason] = dropped.get(reason, 0) + 1
            continue
        fresh.append(r)
    if dropped:
        print("descartados por filtro fino: " + ", ".join("%s %d" % (k, v) for k, v in dropped.items()), file=sys.stderr)
    fresh.sort(key=lambda r: (r["age_days"] if r["age_days"] is not None else 99, r["bids"] or 0))
    today = date.today().isoformat()
    if not args.dry_run:
        for r in fresh:
            seen[r["id"]] = {"title": r["title"], "url": r["url"], "first_seen": today}
        args.state.parent.mkdir(parents=True, exist_ok=True)
        args.state.write_text(json.dumps(seen, ensure_ascii=False, indent=1), encoding="utf-8")
    return fresh, len(pool)


def message(rows, limit=8):
    from daily_digest import esc
    lines = ["💼 <b>Proyectos BI en Workana</b> (%d nuevos)" % len(rows), ""]
    keyboard = []
    for i, r in enumerate(rows[:limit], 1):
        extra = " · ".join(x for x in (r["country"], r["budget"], "%s propuestas" % r["bids"] if r["bids"] is not None else None,
                                       r["posted"]) if x)
        lines.append("<b>%d. %s</b>" % (i, esc(r["title"])))
        lines.append("  %s" % esc(extra))
        lines.append("")
        keyboard.append([{"text": "🔗 Ver %d" % i, "url": r["url"]}])
    if len(rows) > limit:
        lines.append("<i>+%d más (se guardaron como vistos).</i>" % (len(rows) - limit))
    return "\n".join(lines), {"inline_keyboard": keyboard}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--pages", type=int, default=1)
    r = sub.add_parser("run")
    r.add_argument("--queries", nargs="*", default=QUERIES)
    r.add_argument("--pages", type=int, default=2)
    r.add_argument("--max-age", type=int, default=7, help="dias")
    r.add_argument("--max-bids", type=int, default=MAX_BIDS, help="descarta con mas propuestas que esto (0 = no filtrar)")
    r.add_argument("--min-budget", type=int, default=MIN_BUDGET_USD, help="descarta si el tope del presupuesto en USD es menor (0 = no filtrar)")
    r.add_argument("--pause", type=float, default=3)
    r.add_argument("--state", type=Path, default=STATE)
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--send", action="store_true", help="mandar el resumen por Telegram")
    args = ap.parse_args()

    if args.cmd == "search":
        json.dump(search(args.query, args.pages), sys.stdout, ensure_ascii=False, indent=1)
        print()
        return 0

    rows, found = run(args)
    print("encontrados %d, nuevos con senal de BI %d" % (found, len(rows)), file=sys.stderr)
    if args.send and rows and not args.dry_run:
        sys.path.insert(0, str(ROOT / "tools"))
        from daily_digest import HUB_ENV, read_env, send
        text, markup = message(rows)
        send(read_env(HUB_ENV), text, markup)
    json.dump([{k: v for k, v in r.items() if k != "description"} for r in rows], sys.stdout, ensure_ascii=False, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
