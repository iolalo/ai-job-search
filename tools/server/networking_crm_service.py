#!/usr/bin/env python3
r"""Microservicio de import de LinkedIn para el Home Server.

  systemd Type=simple + EnvironmentFile + http.server, sin deps (stdlib pura).

Flujo (GET /run), disparado a diario por el workflow de n8n:
  0. corre CHATGPT_SCRIPT: importa las conversaciones de ChatGPT que haya en
     la carpeta inbox del Personal Hub (en Windows, PersonalHub/inbox en la unidad J:). Siempre, haya
     o no un zip nuevo de LinkedIn.
  1. busca el .zip mas nuevo en DROP_DIR  (= carpeta SMB \\192.168.0.31\Entrevistas\LinkedIn-CRM)
  2. si ya fue procesado (marker .processed) y no viene ?force=1 -> no hace nada
  3. corre IMPORT_SCRIPT con ese zip: importa postulaciones y contactos al
     Postgres del Personal Hub (fuente unica desde 2026-10-10)
  4. escribe el marker y responde JSON con el resumen

Historia: hasta 2026-10-10 este servicio generaba el Networking CRM como
notas de Obsidian (y antes, en Notion). Esas notas quedaron congeladas; los
scripts viejos (build_networking_crm.py, sync_networking_obsidian.py,
sync_networking_notion.py) ya no se usan y se dejan solo como referencia.

Deploy:
  /opt/networking-crm/networking_crm_service.py   (este archivo)
  /opt/personal-hub/scripts/import-linkedin.sh    (lo que realmente importa)
  /etc/systemd/system/networking-crm.service
"""
import http.server
import json
import os
import sys
import glob
import fcntl
import subprocess
import traceback

DROP_DIR = os.environ.get('DROP_DIR', '/srv/data/Entrevistas/LinkedIn-CRM')
PORT = int(os.environ.get('PORT', '9091'))
IMPORT_SCRIPT = os.environ.get('IMPORT_SCRIPT', '/opt/personal-hub/scripts/import-linkedin.sh')
CHATGPT_SCRIPT = os.environ.get('CHATGPT_SCRIPT', '/opt/personal-hub/scripts/import-chatgpt-inbox.sh')
MARKER = os.path.join(DROP_DIR, '.processed')
LOCK_FILE = '/tmp/networking_crm.lock'


def _newest_zip():
    zips = sorted(glob.glob(os.path.join(DROP_DIR, '*.zip')), key=os.path.getmtime)
    return zips[-1] if zips else None


def run_chatgpt():
    """Import de la inbox de ChatGPT. Un fallo aca no frena el de LinkedIn."""
    try:
        proc = subprocess.run([CHATGPT_SCRIPT], capture_output=True, text=True, timeout=900)
    except Exception as exc:
        return {'status': 'error', 'detail': str(exc)[-400:]}
    if proc.returncode != 0:
        return {'status': 'error', 'detail': (proc.stderr or proc.stdout)[-800:]}
    # stderr trae el ruido de docker compose; el reporte del import va por stdout.
    return {'status': 'ok', 'output': proc.stdout.strip().splitlines()}


def run(force=False):
    result = run_linkedin(force=force)
    result['chatgpt'] = run_chatgpt()
    return result


def run_linkedin(force=False):
    zip_path = _newest_zip()
    if not zip_path:
        return {'status': 'no_zip', 'drop_dir': DROP_DIR}

    sig = '%s:%d' % (os.path.basename(zip_path), int(os.path.getmtime(zip_path)))
    prev = open(MARKER).read().strip() if os.path.exists(MARKER) else ''
    if sig == prev and not force:
        return {'status': 'already_processed', 'zip': os.path.basename(zip_path)}

    proc = subprocess.run([IMPORT_SCRIPT, zip_path], capture_output=True, text=True, timeout=900)
    if proc.returncode != 0:
        # Sin marker: la proxima corrida lo reintenta.
        return {'status': 'error', 'zip': os.path.basename(zip_path),
                'detail': (proc.stderr or proc.stdout)[-800:]}

    with open(MARKER, 'w') as fh:
        fh.write(sig)
    return {'status': 'ok', 'zip': os.path.basename(zip_path),
            'output': proc.stdout.strip().splitlines()}


class Handler(http.server.BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split('?')[0]
        if path == '/health':
            return self._send(200, {'status': 'ok', 'drop_dir': DROP_DIR,
                                    'import_script': IMPORT_SCRIPT})
        if path != '/run':
            return self._send(404, {'status': 'not_found'})

        force = 'force=1' in self.path
        lock = open(LOCK_FILE, 'w')
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return self._send(409, {'status': 'busy'})
        try:
            self._send(200, run(force=force))
        except Exception:
            self._send(500, {'status': 'error', 'detail': traceback.format_exc()[-800:]})
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
            lock.close()

    def log_message(self, *a):
        pass


if __name__ == '__main__':
    if '--once' in sys.argv:
        print(json.dumps(run(force='--force' in sys.argv), ensure_ascii=False, indent=1))
        sys.exit(0)
    os.makedirs(DROP_DIR, exist_ok=True)
    srv = http.server.ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
    print('networking-crm service on :%d  drop=%s' % (PORT, DROP_DIR))
    srv.serve_forever()
