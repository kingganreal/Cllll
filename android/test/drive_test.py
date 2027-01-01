"""The debug APK against a pretend Google Drive on this computer. See phone.py.

Google's own sign-in screens can't be tested here: the debug build skips them.
"""
import json, re, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
from phone import *

files = {}      # Drive file id -> {name, description, appProperties, path}
requests = []   # (method, path, Range)
cut = {'next': True}


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        u = urlparse(self.path)
        requests.append(('GET', u.path, self.headers.get('Range')))
        if self.headers.get('Authorization') != 'Bearer test': return self.send_error(401)
        if u.path == '/drive/v3/files':
            assert "mimeType='video/mp4'" in parse_qs(u.query)['q'][0]
            # one file a page, to walk through the pages
            ids = list(files)
            i = int(parse_qs(u.query).get('pageToken', ['0'])[0])
            out = [{'id': k, 'name': files[k]['name'], 'size': str(os.path.getsize(files[k]['path'])),
                    'description': json.dumps(files[k]['meta']), 'appProperties': files[k]['app']} for k in ids[i:i + 1]]
            body = json.dumps({'files': out, **({'nextPageToken': str(i + 1)} if i + 1 < len(ids) else {})}).encode()
            self.send_response(200); self.send_header('Content-Length', str(len(body))); self.end_headers()
            self.wfile.write(body)
            return
        data = open(files[u.path.split('/')[-1]]['path'], 'rb').read()
        start = int((self.headers.get('Range') or 'bytes=0-')[6:-1])
        self.send_response(206 if start else 200)
        self.send_header('Content-Length', str(len(data) - start)); self.end_headers()
        if cut['next']:  # the first download breaks off half way
            cut['next'] = False
            self.wfile.write(data[:len(data) // 2]); self.wfile.flush(); self.connection.close()
            return
        self.wfile.write(data[start:])

    def other(self):
        requests.append((self.command, self.path, None)); self.send_error(500)
    do_POST = do_PATCH = do_PUT = do_DELETE = other


def put(fid, name, kind, crop=None, app=True):
    clip_file(f'{fid}.mp4', kind)
    files[fid] = {'path': f'{OUT}/{fid}.mp4', 'name': f'{name}.stage-{kind}.mp4', 'app': {'fancamId': 'c-' + fid, 'kind': 'video'} if app else {},
                  'meta': {'id': 'c-' + fid, 'name': name, 'layout': kind, 'created': 1790000000000 + len(files), 'crop': crop or {'x': 0, 'y': 0, 'w': 1, 'h': 1}}}


def listed(): return [n.get('text') for n in nodes() if n.get('text')]


def again():
    """Leave the app and come back, past the pause between checks."""
    sh('input', 'keyevent', 'HOME'); time.sleep(16)
    start(); time.sleep(4)
    return listed()


def run():
    threading.Thread(target=ThreadingHTTPServer(('0.0.0.0', 8799), Fake).serve_forever, daemon=True).start()
    put('f1', '설윤 하나', 'sbs', {'x': 0.5, 'y': 0, 'w': 0.5, 'h': 1})
    put('f2', 'two', 'circle', app=False)
    put('f3', 'three', 'tb')
    install()
    sh('appops', 'set', PKG, 'SYSTEM_ALERT_WINDOW', 'allow')
    os.replace(files['f3']['path'], f'{OUT}/three.stage-tb.mp4'); files['f3']['path'] = f'{OUT}/three.stage-tb.mp4'
    start()
    check('offers to connect', bool(find('드라이브 연결')))
    give('three.stage-tb.mp4')  # put in by hand first
    shot('1-before')
    tap('드라이브 연결')
    check('fetches', bool(find('새 클립 2개를 받았어요', 30)))
    t = listed(); shot('2-after')
    check('clips appear', '설윤 하나' in t and 'two' in t, t)
    check('the one put in by hand is not doubled', t.count('three') == 1, t)
    check('and not downloaded', not any(p.endswith('/f3') for _, p, _ in requests))
    check('goes on after a broken download', any(r for _, _, r in requests), [r for _, _, r in requests])

    row = next(list(map(int, re.findall(r'-?\d+', n.get('bounds')))) for n in nodes() if n.get('text') == '설윤 하나')
    up = [list(map(int, re.findall(r'-?\d+', n.get('bounds')))) for n in nodes() if n.get('text') == '띄우기']
    b = min(up, key=lambda q: abs(q[1] + q[3] - row[1] - row[3]))
    sh('input', 'tap', str((b[0] + b[2]) // 2), str((b[1] + b[3]) // 2)); time.sleep(2)
    x, y, ww, h, _ = window('fancam-')
    check('crop: shape', abs(ww / h - 180 / 480) < 0.01, (ww, h))
    im = shot('3-crop')
    p = im.getpixel((x + ww // 4, y + h // 2))
    check('crop: only the right half', near(p, (0, 0, 254)), p)

    files['f2']['meta']['name'] = 'renamed'
    del files['f1']
    t = again(); shot('4-changed')
    check('a new name arrives', 'renamed' in t and 'two' not in t, t)
    check('deleted elsewhere: gone here', '설윤 하나' not in t, t)
    check('and off the screen', window('fancam-') is None)

    # Delete on the phone: stays deleted, Drive untouched.
    row = next(list(map(int, re.findall(r'-?\d+', n.get('bounds')))) for n in nodes() if n.get('text') == 'renamed')
    dels = [list(map(int, re.findall(r'-?\d+', n.get('bounds')))) for n in nodes() if n.get('text') == '삭제']
    b = min(dels, key=lambda q: abs(q[1] + q[3] - row[1] - row[3]))
    sh('input', 'tap', str((b[0] + b[2]) // 2), str((b[1] + b[3]) // 2)); time.sleep(1)
    box = [n for n in nodes() if n.get('text') in ('삭제',) and (n.get('class') or '').endswith('Button')]
    q = list(map(int, re.findall(r'-?\d+', box[-1].get('bounds'))))
    sh('input', 'tap', str((q[0] + q[2]) // 2), str((q[1] + q[3]) // 2)); time.sleep(1)
    t = again(); shot('5-deleted')
    check('deleted here: stays deleted', 'renamed' not in t, t)
    tap('다시 받기')
    check('and can come back', bool(find('새 클립 1개를 받았어요', 20)))

    keep = dict(files); files.clear()
    t = again()
    check('an empty Drive deletes nothing', 'renamed' in t and 'three' in t, t)
    files.update(keep)
    check('never writes to Drive', all(m == 'GET' for m, _, _ in requests), [r for r in requests if r[0] != 'GET'])


main(run)
