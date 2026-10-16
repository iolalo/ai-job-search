"""Utilidades compartidas para escribir el Networking CRM como notas de Obsidian.

Una nota .md por contacto, frontmatter YAML. Clave = 'linkedin' (URL).
Ver sync_networking_obsidian.py para el reemplazo de sync_networking_notion.py.
"""
import os
import re
import glob
import yaml

FRONTMATTER_RE = re.compile(r'^---\n(.*?)\n---\n?(.*)$', re.DOTALL)

# Campos que el sync escribe/pisa en cada corrida. El resto (Estado, Ultimo
# contacto, Proxima accion, Notas) es del humano y nunca se toca despues de
# creado.
SYNC_FIELDS = {'contacto', 'linkedin', 'conectado_el', 'email', 'empresa', 'rol',
               'grupo', 'score', 'señales', 'postulaciones_empresa', 'motivo',
               'sigue_conectado', 'sync_actualizado'}

MANUAL_DEFAULTS = {
    'estado': 'Sin contactar',
    'ultimo_contacto': None,
    'proxima_accion': '',
    'notas': '',
}


def slugify_filename(name):
    safe = re.sub(r'[\\/:*?"<>|]', '', name).strip()
    safe = re.sub(r'\s+', ' ', safe)
    return safe or 'contacto'


def read_note(path):
    """Devuelve (frontmatter_dict, body_str) de una nota existente."""
    with open(path, encoding='utf-8') as fh:
        text = fh.read()
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}, text
    fm = yaml.safe_load(m.group(1)) or {}
    return fm, m.group(2)


def write_note(path, frontmatter, body=''):
    fm_text = yaml.safe_dump(frontmatter, allow_unicode=True, sort_keys=False,
                              default_flow_style=False)
    with open(path, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('---\n%s---\n%s' % (fm_text, body))


def index_vault(folder, key='linkedin'):
    """Devuelve {valor_de(key): path} de todas las notas .md de la carpeta."""
    out = {}
    for path in glob.glob(os.path.join(folder, '*.md')):
        try:
            fm, _ = read_note(path)
        except Exception:
            continue
        val = fm.get(key)
        if val:
            out[val] = path
    return out


def unique_path(folder, base_name, existing_paths):
    """Nombre de archivo unico dentro de folder, evitando colisiones."""
    candidate = os.path.join(folder, base_name + '.md')
    if candidate not in existing_paths and not os.path.exists(candidate):
        return candidate
    i = 2
    while True:
        candidate = os.path.join(folder, '%s (%d).md' % (base_name, i))
        if candidate not in existing_paths and not os.path.exists(candidate):
            return candidate
        i += 1
