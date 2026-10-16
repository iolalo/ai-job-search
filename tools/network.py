#!/usr/bin/env python3
"""A quien conozco en la empresa de un aviso (contactos de LinkedIn en el Hub).

Lee /api/contacts/by-company del Personal Hub y elige a quien conviene
escribirle para pedir un referido: primero recruiters / RRHH, despues gente de
datos o BI, despues el resto por grupo (A > B > C) y puntaje.
"""
import json
import re
import sys
import urllib.parse
import urllib.request

RECRUITER = re.compile(r"recruit|talent|selecci|rrhh|recursos humanos|\bpeople\b|hrbp|human resources|"
                       r"headhunt|adquisici|sourcer|reclut|capital humano", re.I)
DATA = re.compile(r"business intelligence|\bbi\b|power ?bi|data|datos|analytics|anal[ií]tica", re.I)
GROUP_ORDER = {"A": 0, "B": 1, "C": 2, "D": 3}


def contacts_at(company, hub_url, cache=None):
    """Contactos (siguen conectados) en esa empresa, o [] si el Hub no responde."""
    if cache is not None and company in cache:
        return cache[company]
    url = "%s/api/contacts/by-company?company=%s" % (hub_url.rstrip("/"), urllib.parse.quote(company or ""))
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            found = json.loads(resp.read().decode()).get("contacts", [])
    except Exception as exc:
        print("contactos no disponibles para %r: %s" % (company, exc), file=sys.stderr)
        found = []
    if cache is not None:
        cache[company] = found
    return found


def kind(contact):
    role = contact.get("role_title") or ""
    if RECRUITER.search(role):
        return "recruiter"
    if DATA.search(role):
        return "data"
    return "other"


def ranked(contacts):
    order = {"recruiter": 0, "data": 1, "other": 2}
    return sorted(contacts, key=lambda c: (order[kind(c)], GROUP_ORDER.get(c.get("grupo") or "", 9),
                                           -(c.get("score") or 0)))


def summary(contacts, limit=2):
    """'Fulana (Recruiter), Mengano (Data Analyst) y 3 más'."""
    best = ranked(contacts)
    names = ["%s (%s)" % (c["full_name"], (c.get("role_title") or "sin puesto")[:40]) for c in best[:limit]]
    rest = len(best) - limit
    return ", ".join(names) + (" y %d más" % rest if rest > 0 else "")
