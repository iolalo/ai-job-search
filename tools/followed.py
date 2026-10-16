#!/usr/bin/env python3
"""Empresas que sigo en LinkedIn, leidas del Personal Hub (/api/followed-companies).

company_key() es copia de personal-hub/backend/app/services/company.py: las dos
tienen que normalizar igual para que el cruce funcione (si cambia alla,
cambiarla aca).
"""
import json
import re
import sys
import urllib.request

_ACCENTS = str.maketrans("áéíóúñü", "aeiounu")
_NOISE = re.compile(
    r"\b(sas|s a s|s a|s r l|srl|inc|argentina|arg|latam|sudamerica|"
    r"group|grupo|co|ltda|ltd|holding|holdings)\b"
)


def company_key(name):
    s = re.sub(r"\s+", " ", (name or "").strip().lower()).translate(_ACCENTS)
    s = re.sub(r"[.,|]", " ", s)
    s = _NOISE.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def followed_companies(hub_url):
    """Empresas que sigo (con su id de LinkedIn si ya se resolvio), o [] si el
    Hub no responde (sin la lista se pierde la marca, no se frena la corrida)."""
    try:
        with urllib.request.urlopen("%s/api/followed-companies" % hub_url.rstrip("/"), timeout=15) as resp:
            return json.loads(resp.read().decode())
    except Exception as exc:
        print("empresas seguidas no disponibles: %s" % exc, file=sys.stderr)
        return []


def followed_keys(hub_url):
    return {c["company_key"] for c in followed_companies(hub_url)}


def is_followed(company, keys):
    return bool(keys) and company_key(company) in keys
