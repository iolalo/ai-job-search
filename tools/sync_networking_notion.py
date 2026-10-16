"""Sincroniza networking-crm.json -> base de Notion "Networking CRM - Busqueda BI".

Reglas:
- Clave = URL de LinkedIn (propiedad "LinkedIn").
- Escribe SOLO columnas de datos. NUNCA toca: Estado, Ultimo contacto, Proxima accion, Notas.
- Contacto nuevo -> pagina nueva con Estado "Sin contactar" (o "A contactar" si Grupo A).
- Contacto cuya URL ya no esta en Connections.csv -> "Sigue conectado" = false (no se borra).
- Alcance: Grupos A/B/C. Grupo D se ignora.

Uso:
    python tools/sync_networking_notion.py [--dry-run] [--build]

Token: env NOTION_TOKEN, si no documents/linkedin/.notion_token
Este mismo modulo es el nucleo del microservicio del server (funcion sync()).
"""
import json, os, sys, time, urllib.request, urllib.error, subprocess

HERE = os.path.dirname(__file__)
JSON_PATH = os.path.join(HERE, '..', 'documents', 'linkedin', 'networking-crm.json')
TOKEN_FILE = os.path.join(HERE, '..', 'documents', 'linkedin', '.notion_token')
DATABASE_ID = 'c1f9add705cb4567b632c7350f33aa48'
NOTION_VERSION = '2022-06-28'
API = 'https://api.notion.com/v1'

# Columnas que el sync tiene permitido escribir. El resto es del humano.
DATA_PROPS = {'Grupo', 'Score', 'Señales', 'Empresa', 'Rol',
              'Postulaciones a la empresa', 'Motivo del score',
              'LinkedIn', 'Email', 'Conectado el', 'Sigue conectado'}

MONTHS = {m: i + 1 for i, m in enumerate(
    ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])}


def get_token():
    t = os.environ.get('NOTION_TOKEN')
    if t:
        return t.strip()
    with open(TOKEN_FILE, encoding='utf-8') as fh:
        return fh.read().strip()


def iso_date(s):
    try:
        dd, mm, yy = s.split()
        return '%04d-%02d-%02d' % (int(yy), MONTHS[mm], int(dd))
    except Exception:
        return None


def api(method, path, token, body=None):
    data = json.dumps(body).encode('utf-8') if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        'Authorization': 'Bearer ' + token,
        'Notion-Version': NOTION_VERSION,
        'Content-Type': 'application/json',
    })
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            payload = e.read().decode('utf-8', 'replace')
            if e.code == 429 and attempt < 3:
                time.sleep(1 + attempt)
                continue
            raise RuntimeError('%s %s -> %s %s' % (method, path, e.code, payload))
        except urllib.error.URLError:
            if attempt < 3:
                time.sleep(1 + attempt)
                continue
            raise


def props_for(rec, creating):
    p = {
        'Grupo': {'select': {'name': rec['grupo']}},
        'Score': {'number': rec['score']},
        'Señales': {'multi_select': [{'name': s} for s in rec['senales']]},
        'Empresa': {'rich_text': [{'text': {'content': rec['empresa'][:1900]}}]},
        'Rol': {'rich_text': [{'text': {'content': rec['rol'][:1900]}}]},
        'Postulaciones a la empresa': {'number': rec['postulaciones_empresa']},
        'Motivo del score': {'rich_text': [{'text': {'content': rec['motivo'][:1900]}}]},
        'LinkedIn': {'url': rec['linkedin']},
        'Sigue conectado': {'checkbox': True},
    }
    di = iso_date(rec['conectado_el'])
    if di:
        p['Conectado el'] = {'date': {'start': di}}
    if rec.get('email'):
        p['Email'] = {'email': rec['email']}
    if creating:
        p['Contacto'] = {'title': [{'text': {'content': rec['contacto']}}]}
        p['Estado'] = {'select': {'name': 'A contactar' if rec['grupo'] == 'A' else 'Sin contactar'}}
    return p


def query_all(token):
    """Devuelve {linkedin_url: page} de toda la base."""
    out = {}
    cursor = None
    while True:
        body = {'page_size': 100}
        if cursor:
            body['start_cursor'] = cursor
        res = api('POST', '/databases/%s/query' % DATABASE_ID, token, body)
        for pg in res['results']:
            u = (pg['properties'].get('LinkedIn') or {}).get('url')
            if u:
                out[u] = pg
        if not res.get('has_more'):
            return out
        cursor = res['next_cursor']


def sync_data(data, token=None, dry_run=False):
    """Upsert de un dict {records, all_connection_urls} (no lee archivo)."""
    token = token or get_token()
    abc = [r for r in data['records'] if r['grupo'] in ('A', 'B', 'C')]
    all_conn = set(data.get('all_connection_urls', []))

    existing = query_all(token)
    created = updated = disconnected = 0

    for rec in abc:
        url = rec['linkedin']
        pg = existing.get(url)
        if pg is None:
            if dry_run:
                print('CREATE  %-32s %s' % (rec['contacto'], rec['empresa']))
            else:
                api('POST', '/pages', token, {
                    'parent': {'database_id': DATABASE_ID},
                    'properties': props_for(rec, creating=True)})
            created += 1
        else:
            if dry_run:
                print('UPDATE  %-32s %s' % (rec['contacto'], rec['empresa']))
            else:
                api('PATCH', '/pages/%s' % pg['id'], token,
                    {'properties': props_for(rec, creating=False)})
            updated += 1

    # desconexiones: pagina con URL que ya no esta en Connections.csv
    if all_conn:
        for url, pg in existing.items():
            still = (pg['properties'].get('Sigue conectado') or {}).get('checkbox')
            if still and url not in all_conn:
                if dry_run:
                    title = ''.join(t['plain_text'] for t in
                                    (pg['properties'].get('Contacto') or {}).get('title', []))
                    print('DISCONNECT  %s' % title)
                else:
                    api('PATCH', '/pages/%s' % pg['id'], token,
                        {'properties': {'Sigue conectado': {'checkbox': False}}})
                disconnected += 1

    return {'creados': created, 'actualizados': updated,
            'desconectados': disconnected, 'total_abc': len(abc)}


def sync(dry_run=False):
    """Version CLI: lee networking-crm.json del repo."""
    return sync_data(json.load(open(JSON_PATH, encoding='utf-8')), dry_run=dry_run)


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--build' in args:
        subprocess.run([sys.executable, os.path.join(HERE, 'build_networking_crm.py')], check=True)
    s = sync(dry_run='--dry-run' in args)
    print(json.dumps(s, ensure_ascii=False))
