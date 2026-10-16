"""Senal de red de una empresa: a quien conozco ahi y si ya me postule.

Consulta el Personal Hub (Postgres en el home server), que es la fuente unica
de contactos y postulaciones. La API del hub solo escucha en localhost del
server, asi que la consulta viaja por SSH.

Uso:
    python tools/network_signal.py "<Empresa>"          # resumen legible
    python tools/network_signal.py "<Empresa>" --json   # respuesta cruda

Config por variables de entorno (con defaults del home server):
    HUB_SSH      root@192.168.0.31
    HUB_SSH_KEY  ~/.ssh/id_ed25519_nas
    HUB_API      http://localhost:8001/api
"""
import json
import os
import shlex
import subprocess
import sys

HUB_SSH = os.environ.get("HUB_SSH", "root@192.168.0.31")
HUB_SSH_KEY = os.environ.get("HUB_SSH_KEY", os.path.expanduser("~/.ssh/id_ed25519_nas"))
HUB_API = os.environ.get("HUB_API", "http://localhost:8001/api")


def fetch(company):
    remote = "curl -sS -m 10 -G --data-urlencode %s %s" % (
        shlex.quote("company=" + company), shlex.quote(HUB_API + "/contacts/by-company"),
    )
    out = subprocess.run(
        ["ssh", "-i", HUB_SSH_KEY, "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", HUB_SSH, remote],
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip() or "ssh/curl devolvio %d" % out.returncode)
    return json.loads(out.stdout)


def render(data):
    contacts = data["contacts"]
    apps = data["job_applications"]
    lines = []
    if not contacts:
        lines.append("Red: sin conexiones de LinkedIn en %s." % data["company"])
    else:
        lines.append("Red: %d contacto(s) en %s. Escribir antes de postular." % (len(contacts), data["company"]))
        for c in contacts:
            grupo = "grupo %s" % c["grupo"] if c["grupo"] else "sin grupo"
            lines.append("  - %s | %s | %s | %s" % (
                c["full_name"], c["role_title"] or "(sin puesto)", grupo, c["status"],
            ))
            if c["next_action"]:
                lines.append("      proxima accion: %s" % c["next_action"])
            lines.append("      %s" % c["linkedin_url"])
    if apps:
        lines.append("Postulaciones previas a esta empresa: %d" % len(apps))
        for a in apps[:5]:
            lines.append("  - %s | %s | %s" % ((a["applied_at"] or "")[:10], a["role_title"], a["status"]))
    else:
        lines.append("Postulaciones previas a esta empresa: ninguna.")
    return "\n".join(lines)


def main():
    args = [a for a in sys.argv[1:] if a != "--json"]
    if len(args) != 1:
        print(__doc__)
        sys.exit(2)
    try:
        data = fetch(args[0])
    except Exception as exc:
        # Sin server no hay senal: se informa y se sigue, no frena la evaluacion.
        print("Red: no disponible (%s)." % exc)
        sys.exit(1)
    if "--json" in sys.argv:
        print(json.dumps(data, ensure_ascii=False, indent=1))
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(render(data))


if __name__ == "__main__":
    main()
