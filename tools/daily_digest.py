#!/usr/bin/env python3
"""Manda por Telegram el resumen del ranking diario (salida de daily_rank.py).

Un mensaje por portal con su top N, cada aviso con un boton "Me postulé"
(callback "ap:<id>", lo atiende el bot del Personal Hub y registra la
postulacion) y un boton para abrir el aviso:
- LinkedIn y Computrabajo: rankeados hoy (sin vetos, score >= minimo).
- Bumeran: sin puntaje (solo hay titulo); los N mas nuevos en estado "listed"
  de seen_jobs.json, que pasan a "sent" al mandarse.

El token y el chat id se leen del .env del Personal Hub, el mismo que usa el
bot: no se duplican secretos.

Uso:
  python3 tools/daily_rank.py | python3 tools/daily_digest.py [--top 5] [--min-score 45]
"""
import argparse
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import followed  # noqa: E402
import rank_state  # noqa: E402
from daily_scrape import linkedin_id, portal_of  # noqa: E402

HUB_ENV = Path("/opt/personal-hub/.env")
PORTAL_NAMES = {"linkedin": "LinkedIn", "computrabajo": "Computrabajo"}


def read_env(path):
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def build_messages(report, top, min_score, listed=(), following=frozenset(), followed_min_score=30):
    """Un mensaje por portal con su top N: [(texto, teclado)]. Antes va uno con
    los avisos de empresas que sigo, con un umbral mas bajo (no se repiten
    despues en su portal)."""
    if report.get("error"):
        return [("⚠️ La corrida diaria falló en: %s. Detalle en /var/log/job-search/ en el server."
                 % esc(report["error"]), None)]
    vetoed = len(report.get("vetoed", []))
    ranked_all = report.get("ranked", [])
    mine = [r for r in ranked_all
            if followed.is_followed(r.get("company"), following) and (r.get("score") or 0) >= followed_min_score]
    good = [r for r in ranked_all if (r.get("score") or 0) >= min_score and r not in mine]
    messages = [portal_message("⭐ empresas que seguís", mine[:top])] if mine else []
    for portal, name in PORTAL_NAMES.items():
        ranked = [r for r in good if portal_of(r.get("url")) == portal][:top]
        if ranked:
            messages.append(portal_message(name, ranked))
    if listed:
        messages.append(portal_message("Bumeran", listed, scored=False))
    if not messages:
        return [("🗞 Resumen diario: hoy no hay avisos nuevos que valgan la pena (%d descartados por ubicación/idioma)."
                 % vetoed, None)]
    if vetoed:
        text, markup = messages[-1]
        messages[-1] = (text + "\n<i>%d descartados por ubicación o idioma.</i>" % vetoed, markup)
    return messages


def portal_message(name, ranked, scored=True):
    lines = ["🗞 <b>Avisos nuevos de hoy · %s</b> (%d)" % (name, len(ranked)), ""]
    if not scored:
        lines[1:] = ["<i>Sin puntaje: Bumeran no deja leer la descripción. Filtrados por título.</i>", ""]
    keyboard = []
    for i, r in enumerate(ranked, 1):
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
        lines.append("")
        row = []
        job_id = linkedin_id(r.get("url"))
        if job_id:
            row.append({"text": "✅ Me postulé %d" % i, "callback_data": "ap:%s" % job_id})
        row.append({"text": "🔗 Ver %d" % i, "url": r.get("url")})
        keyboard.append(row)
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
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--min-score", type=int, default=45)
    ap.add_argument("--followed-min-score", type=int, default=30)
    ap.add_argument("--hub-url", default="http://127.0.0.1:8001")
    ap.add_argument("--env", type=Path, default=HUB_ENV)
    ap.add_argument("--state", type=Path, default=rank_state.STATE)
    ap.add_argument("--print", action="store_true", help="mostrar los mensajes en vez de mandarlos")
    args = ap.parse_args()

    report = json.load(sys.stdin)
    doc, seen = rank_state.load_state(args.state)
    listed_keys = sorted((k for k, e in seen.items() if e.get("status") == "listed"),
                         key=lambda k: int(linkedin_id(seen[k]["url"])[3:]), reverse=True)[: args.top]
    listed = [seen[k] for k in listed_keys]
    following = followed.followed_keys(args.hub_url) if not report.get("error") else set()
    messages = build_messages(report, args.top, args.min_score, listed, following, args.followed_min_score)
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
