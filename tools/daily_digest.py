#!/usr/bin/env python3
"""Manda por Telegram el resumen del ranking diario (salida de daily_rank.py).

Top N avisos rankeados hoy (sin vetos, score >= minimo), cada uno con un boton
"Me postulé" (callback "ap:<id de LinkedIn>", lo atiende el bot del Personal
Hub y registra la postulacion) y un boton para abrir el aviso.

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
from daily_scrape import linkedin_id  # noqa: E402

HUB_ENV = Path("/opt/personal-hub/.env")


def read_env(path):
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def build_message(report, top, min_score):
    if report.get("error"):
        return "⚠️ La corrida diaria falló en: %s. Detalle en /var/log/job-search/ en el server." % esc(report["error"]), None
    ranked = [r for r in report.get("ranked", []) if (r.get("score") or 0) >= min_score][:top]
    vetoed = len(report.get("vetoed", []))
    if not ranked:
        return "🗞 Resumen diario: hoy no hay avisos nuevos que valgan la pena (%d descartados por ubicación/idioma)." % vetoed, None

    lines = ["🗞 <b>Avisos nuevos de hoy</b>", ""]
    keyboard = []
    for i, r in enumerate(ranked, 1):
        flags = []
        if r.get("location_verdict") == "FLAG":
            flags.append("⚠ modalidad")
        if r.get("language_gate") == "FLAG":
            flags.append("⚠ inglés")
        lines.append("<b>%d. %s</b> — %s · <b>%s</b>%s" % (
            i, esc(r.get("title")), esc(r.get("company")), r.get("score"),
            ("  " + " ".join(flags)) if flags else ""))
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
    if vetoed:
        lines.append("<i>%d descartados por ubicación o idioma.</i>" % vetoed)
    return "\n".join(lines), {"inline_keyboard": keyboard}


def esc(text):
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--min-score", type=int, default=45)
    ap.add_argument("--env", type=Path, default=HUB_ENV)
    ap.add_argument("--print", action="store_true", help="mostrar el mensaje en vez de mandarlo")
    args = ap.parse_args()

    report = json.load(sys.stdin)
    text, markup = build_message(report, args.top, args.min_score)
    if args.print:
        print(text)
        print(json.dumps(markup, ensure_ascii=False))
        return 0
    env = read_env(args.env)
    payload = {"chat_id": env["TELEGRAM_ALLOWED_CHAT_ID"], "text": text, "parse_mode": "HTML",
               "disable_web_page_preview": True}
    if markup:
        payload["reply_markup"] = markup
    req = urllib.request.Request("https://api.telegram.org/bot%s/sendMessage" % env["TELEGRAM_BOT_TOKEN"],
                                 data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        ok = json.loads(resp.read().decode()).get("ok")
    print("enviado" if ok else "telegram respondio ok=false")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
