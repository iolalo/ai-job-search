#!/usr/bin/env python3
"""Manda por Telegram el resumen del ranking diario (salida de daily_rank.py).

Se manda en cuatro tandas a lo largo de la manana (cron; --slot):
  1 (10:00)  ⭐ empresas que sigo + LinkedIn 1 a 5
  2 (11:00)  Computrabajo 1 a 5
  3 (12:00)  LinkedIn 6 a 10
  4 (13:00)  Computrabajo 6 a 10 + Bumeran
--slot 0 manda todo junto. Las tandas 2 a 4 leen el ranking que guardo la
corrida de las 10:00 (--report).

Cada aviso trae un boton "Me postulé" (callback "ap:<id>", lo atiende el bot
del Personal Hub y registra la postulacion), uno "Rechazar" (callback
"rj:<id>": el bot lo saca del mensaje, lo guarda en job_rejections y pregunta
el motivo) y otro para abrir el aviso:
- LinkedIn y Computrabajo: rankeados hoy (sin vetos, score >= minimo).
- ⭐: empresas que sigo en LinkedIn, con umbral mas bajo (no se repiten en su portal).
- Bumeran: sin puntaje (solo hay titulo); los mas nuevos en estado "listed"
  de seen_jobs.json, que pasan a "sent" al mandarse.

El token y el chat id se leen del .env del Personal Hub, el mismo que usa el
bot: no se duplican secretos.

Uso:
  python3 tools/daily_rank.py | python3 tools/daily_digest.py [--slot 0] [--per-slot 5] [--min-score 45]
  python3 tools/daily_digest.py --slot 2 --report /var/lib/job-search/rank-AAAA-MM-DD.json
"""
import argparse
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import followed  # noqa: E402
import network  # noqa: E402
import rank_state  # noqa: E402
from daily_scrape import linkedin_id, portal_of  # noqa: E402

HUB_ENV = Path("/opt/personal-hub/.env")
PORTAL_NAMES = {"linkedin": "LinkedIn", "computrabajo": "Computrabajo", "indeed": "Indeed"}
# Que va en cada tanda: ("followed",) | (portal, n de bloque: 0 = 1 a 5, 1 = 6 a 10) | ("bumeran",)
SLOTS = {
    1: [("followed",), ("linkedin", 0)],
    2: [("computrabajo", 0)],
    3: [("linkedin", 1), ("indeed", 0)],
    4: [("computrabajo", 1), ("indeed", 1), ("bumeran",)],
}
SLOTS[0] = [part for n in (1, 2, 3, 4) for part in SLOTS[n]]
FOLLOWED_MAX = 10
CV_MIN_SCORE = 60  # boton "CV adaptado" solo para buenos matches


def read_env(path):
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def sections(report, min_score, following, followed_min_score):
    """(⭐, {portal: rankeados}) de la corrida, sin repetir un aviso en dos lados."""
    ranked_all = report.get("ranked", [])
    mine = [r for r in ranked_all
            if followed.is_followed(r.get("company"), following) and (r.get("score") or 0) >= followed_min_score]
    good = [r for r in ranked_all if (r.get("score") or 0) >= min_score and r not in mine]
    return mine, {p: [r for r in good if portal_of(r.get("url")) == p] for p in PORTAL_NAMES}


def build_messages(report, slot, per_slot, min_score, listed=(), following=frozenset(), followed_min_score=30,
                   contacts_for=None):
    """Mensajes de una tanda: [(texto, teclado)]. Una tanda sin avisos no manda
    nada, salvo la primera de un dia sin ningun aviso, que lo avisa."""
    if report.get("error"):
        return [("⚠️ La corrida diaria falló en: %s. Detalle en /var/log/job-search/ en el server."
                 % esc(report["error"]), None)] if slot in (0, 1) else []
    vetoed = len(report.get("vetoed", []))
    mine, by_portal = sections(report, min_score, following, followed_min_score)
    messages = []
    for part in SLOTS[slot]:
        if part[0] == "followed":
            if mine:
                messages.append(portal_message("⭐ empresas que seguís", mine[:FOLLOWED_MAX], contacts_for=contacts_for))
        elif part[0] == "bumeran":
            if listed:
                messages.append(portal_message("Bumeran", listed, scored=False))
        else:
            portal, block = part
            chunk = by_portal[portal][block * per_slot:(block + 1) * per_slot]
            if chunk:
                messages.append(portal_message(PORTAL_NAMES[portal], chunk, start=block * per_slot + 1,
                                                contacts_for=contacts_for))
    nothing_today = not mine and not listed and not any(v[:2 * per_slot] for v in by_portal.values())
    if not messages and nothing_today and slot in (0, 1):
        return [("🗞 Resumen diario: hoy no hay avisos nuevos que valgan la pena (%d descartados por ubicación/idioma)."
                 % vetoed, None)]
    if messages and vetoed and slot in (0, 4):
        text, markup = messages[-1]
        messages[-1] = (text + "\n<i>%d descartados por ubicación o idioma.</i>" % vetoed, markup)
    return messages


def portal_message(name, ranked, scored=True, start=1, contacts_for=None):
    """contacts_for(empresa) -> contactos en esa empresa (para "Conocés a..." y
    el boton de pedir referido)."""
    end = start + len(ranked) - 1
    count = "%d a %d" % (start, end) if start > 1 else str(len(ranked))
    lines = ["🗞 <b>Avisos nuevos de hoy · %s</b> (%s)" % (name, count), ""]
    if not scored:
        lines[1:] = ["<i>Sin puntaje: Bumeran no deja leer la descripción. Filtrados por título.</i>", ""]
    keyboard = []
    for i, r in enumerate(ranked, start):
        flags = []
        if r.get("location_verdict") == "FLAG":
            flags.append("⚠ modalidad")
        if r.get("language_gate") == "FLAG":
            flags.append("⚠ inglés")
        if scored:
            lines.append("<b>%d. %s</b> — %s · <b>%s</b>%s" % (
                i, esc(r.get("title")), esc(r.get("company")), r.get("score"),
                ("  " + " ".join(flags)) if flags else ""))
        else:
            lines.append("<b>%d.</b> %s" % (i, esc(r.get("title"))))
        if r.get("strengths"):
            lines.append("  + %s" % esc(r["strengths"][0]))
        if r.get("gaps"):
            lines.append("  − %s" % esc(r["gaps"][0]))
        contacts = contacts_for(r.get("company")) if (contacts_for and scored) else []
        if contacts:
            lines.append("  👥 Conocés a %s" % esc(network.summary(contacts)))
        lines.append("")
        row = []
        job_id = linkedin_id(r.get("url"))
        if job_id and job_id.startswith("in:"):
            # Indeed: el bot del Hub todavia no registra ni rechaza ids "in:" (ni puede leer la ficha
            # para registrar la postulacion), asi que solo el link; no se ofrecen botones que no andan.
            contacts, job_id = [], None
        if job_id:
            row.append({"text": "✅ Me postulé %d" % i, "callback_data": "ap:%s" % job_id})
            row.append({"text": "❌ Rechazar %d" % i, "callback_data": "rj:%s" % job_id})
        row.append({"text": "🔗 Ver %d" % i, "url": r.get("url")})
        keyboard.append(row)
        extras = []
        if contacts and job_id:
            extras.append({"text": "✍️ Referido %d" % i, "callback_data": "rf:%s" % job_id})
        if scored and job_id and (r.get("score") or 0) >= CV_MIN_SCORE and not job_id.startswith("bm:"):
            extras.append({"text": "📄 CV %d" % i, "callback_data": "cv:%s" % job_id})
        if extras:
            keyboard.append(extras)
    return "\n".join(lines), {"inline_keyboard": keyboard}


def esc(text):
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def send(env, text, markup):
    payload = {"chat_id": env["TELEGRAM_ALLOWED_CHAT_ID"], "text": text, "parse_mode": "HTML",
               "disable_web_page_preview": True}
    if markup:
        payload["reply_markup"] = markup
    req = urllib.request.Request("https://api.telegram.org/bot%s/sendMessage" % env["TELEGRAM_BOT_TOKEN"],
                                 data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return bool(json.loads(resp.read().decode()).get("ok"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--slot", type=int, choices=range(5), default=0, help="tanda (1-4); 0 = todo junto")
    ap.add_argument("--per-slot", type=int, default=5)
    ap.add_argument("--report", type=Path, help="ranking guardado (si no, se lee de stdin)")
    ap.add_argument("--top", type=int, default=10, help="avisos de Bumeran por dia")
    ap.add_argument("--min-score", type=int, default=45)
    ap.add_argument("--followed-min-score", type=int, default=30)
    ap.add_argument("--hub-url", default="http://127.0.0.1:8001")
    ap.add_argument("--env", type=Path, default=HUB_ENV)
    ap.add_argument("--state", type=Path, default=rank_state.STATE)
    ap.add_argument("--print", action="store_true", help="mostrar los mensajes en vez de mandarlos")
    args = ap.parse_args()

    if args.report:
        if not args.report.exists():
            print("no hay ranking guardado para hoy (%s): nada que mandar" % args.report)
            return 0
        report = json.loads(args.report.read_text(encoding="utf-8"))
    else:
        report = json.load(sys.stdin)
    doc, seen = rank_state.load_state(args.state)
    wants_bumeran = ("bumeran",) in SLOTS[args.slot]
    listed_keys = sorted((k for k, e in seen.items() if e.get("status") == "listed"),
                         key=lambda k: int(linkedin_id(seen[k]["url"])[3:]), reverse=True)[: args.top] if wants_bumeran else []
    listed = [seen[k] for k in listed_keys]
    following = followed.followed_keys(args.hub_url) if not report.get("error") else set()
    cache = {}
    contacts_for = (lambda company: network.contacts_at(company, args.hub_url, cache)) if not report.get("error") else None
    messages = build_messages(report, args.slot, args.per_slot, args.min_score, listed, following,
                              args.followed_min_score, contacts_for)
    if args.print:
        for text, markup in messages:
            print(text)
            print(json.dumps(markup, ensure_ascii=False))
        return 0
    env = read_env(args.env)
    sent = sum(send(env, text, markup) for text, markup in messages)
    if sent == len(messages) and listed_keys:
        for k in listed_keys:
            seen[k]["status"] = "sent"
        rank_state.save_state(args.state, doc)
    print("enviados %d/%d" % (sent, len(messages)))
    return 0 if sent == len(messages) else 1


if __name__ == "__main__":
    sys.exit(main())
