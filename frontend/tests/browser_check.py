"""Exercise the editor in a real browser; pass --core to compare with the real CLI."""
import argparse
import io
import json
import os
import signal
import shutil
import subprocess
import tempfile
import threading
import time
from email import policy
from email.parser import BytesParser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

FRONTEND = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--browser', default=shutil.which('google-chrome') or shutil.which('chromium'))
parser.add_argument('--core', type=Path)
parser.add_argument('--gallery-dir', type=Path, help='Gallery assets from Hassan’s integrated branch')
args = parser.parse_args()
if not args.browser:
    parser.error('Supply a Chromium or WebKit MiniBrowser executable')
if args.core:
    args.core = args.core.resolve()


def png(image):
    with io.BytesIO() as stream:
        image.save(stream, format='PNG')
        return stream.getvalue()


def sample(seed):
    image = Image.new('RGB', (15, 11))
    image.putdata([((x*29+seed)%256, (y*53+x*7)%256, (x*y*17+seed)%256)
                   for y in range(11) for x in range(15)])
    return png(image)


def process(data, effect):
    if args.core:
        with tempfile.TemporaryDirectory() as directory:
            source, output = [Path(directory) / n for n in ('in.png', 'out.png')]
            source.write_bytes(data)
            payload = dict(input=str(source), output=str(output), filter=effect, threads=4, tile_size=64)
            result = subprocess.run([str(args.core),'--json'], input=json.dumps(payload).encode(),
                                    capture_output=True, check=True, timeout=10)
            assert json.loads(result.stdout)['ok']
            return output.read_bytes()
    with Image.open(io.BytesIO(data)) as original:
        if effect == 'grayscale':
            return png(ImageOps.grayscale(original).convert('RGB'))
        kernel = {'blur':ImageFilter.BLUR, 'sharpen':ImageFilter.SHARPEN, 'sobel':ImageFilter.FIND_EDGES}
        return png(original.filter(kernel[effect]))


sources = {'first':sample(1), 'second':sample(47)}
expected = {f:process(sources['second'], f) for f in ('grayscale','blur','sharpen','sobel')}
uploads, jobs, results, verdict = [], [], [], []
mode = ''
done = threading.Event()


class Handler(SimpleHTTPRequestHandler):
    def reply(self, status, data=b'', kind='application/json'):
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def allowed(self):
        if self.headers.get('Authorization') == 'Bearer fixture-only':
            return True
        self.reply(401)
        return False

    def log_message(self, *args):
        pass

    def do_GET(self):
        global mode
        if self.path == '/test':
            html = b'<!doctype html><iframe style="width:1000px;height:800px" src="/index.html"></iframe><output></output><script type="module" src="/tests/browser.mjs"></script>'
            self.reply(200, html, 'text/html')
        elif self.path.startswith('/test/source/'):
            self.reply(200, sources[self.path.split('/')[-1]], 'image/png')
        elif self.path.startswith('/test/expected/'):
            self.reply(200, expected[self.path.split('/')[-1]], 'image/png')
        elif self.path.startswith('/gallery/') and args.gallery_dir:
            asset = {'/gallery/':'index.html', '/gallery/gallery.css':'gallery.css',
                     '/gallery/gallery.js':'gallery.js'}.get(self.path)
            if not asset:
                return self.reply(404)
            self.reply(200,(args.gallery_dir / asset).read_bytes(),self.guess_type(asset))
        elif self.path.startswith('/jobs?') and self.allowed():
            history = [dict(id=i,status='completed',filter=j['filter'],created_at='2026-12-22T12:00:00Z')
                       for i,j in enumerate(jobs,1)]
            self.reply(200,json.dumps(history).encode())
        elif self.path == '/test/stats':
            self.reply(200, json.dumps({'jobs':jobs,'gallery':bool(args.gallery_dir),'uploadCount':len(uploads)}).encode())
        elif self.path.startswith('/jobs/') and self.path.endswith('/result'):
            if not self.allowed():
                return
            current, mode = mode, ''
            if current == 'get-failure':
                return self.reply(503)
            if current == 'slow-get':
                time.sleep(.7)
            self.reply(200, results[int(self.path.split('/')[2])-1], 'image/png')
        else:
            super().do_GET()

    def do_POST(self):
        global mode
        body = self.rfile.read(int(self.headers.get('Content-Length',0)))
        if self.path == '/test/finish':
            verdict.append(body.decode())
            self.reply(200)
            done.set()
        elif self.path.startswith('/test/mode/'):
            mode = self.path.split('/')[-1]
            self.reply(200)
        elif self.path == '/auth/register':
            payload = json.loads(body)
            assert payload['password'] == 'fixture-123'
            self.reply(409 if payload['email'] == 'taken@example.com' else 201, b'{}')
        elif self.path == '/auth/login':
            assert json.loads(body) == {'email':'qa@example.test','password':'fixture'}
            self.reply(200,b'{"access_token":"fixture-only"}')
        elif self.path == '/images' and self.allowed():
            envelope = ('Content-Type: ' + self.headers['Content-Type'] + '\r\n\r\n').encode() + body
            field = next(BytesParser(policy=policy.default).parsebytes(envelope).iter_parts())
            assert field.get_param('name',header='content-disposition') == 'file'
            uploads.append(field.get_payload(decode=True))
            self.reply(201,json.dumps({'image_id':len(uploads)}).encode())
        elif self.path == '/jobs' and self.allowed():
            if mode == 'job-failure':
                mode = ''
                return self.reply(503)
            if mode in ('expired','missing'):
                code, mode = (401 if mode == 'expired' else 404), ''
                return self.reply(code)
            payload = json.loads(body)
            assert payload['threads'] == 4 and payload['tile_size'] == 64
            jobs.append(payload)
            results.append(process(uploads[payload['image_id']-1],payload['filter']))
            self.reply(201,json.dumps({'status':'completed','job_id':len(jobs)}).encode())


with ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(FRONTEND))) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url = 'http://127.0.0.1:' + str(server.server_port) + '/test'
    with tempfile.TemporaryDirectory() as profile:
        cmd = [args.browser]
        if 'MiniBrowser' not in args.browser:
            cmd += ['--headless','--disable-gpu','--disable-dev-shm-usage','--user-data-dir=' + profile]
        browser = subprocess.Popen(cmd+[url], start_new_session=(os.name == 'posix'))
        try:
            if not done.wait(50):
                raise SystemExit('Browser check timed out; browser exit: ' + str(browser.poll()))
        finally:
            if os.name == 'posix':
                # Chrome can leave renderer processes writing into the profile
                # after its launcher exits. Stop the whole process group first.
                try:
                    os.killpg(browser.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            elif browser.poll() is None:
                browser.terminate()
            try:
                browser.wait(timeout=10)
            except subprocess.TimeoutExpired:
                if os.name == 'posix':
                    try:
                        os.killpg(browser.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                else:
                    browser.kill()
                browser.wait(timeout=10)
    print(verdict[0], '- core PNG comparisons' if args.core else '- HTTP fixture PNG comparisons')
    if verdict[0] != 'PASS':
        raise SystemExit(1)
