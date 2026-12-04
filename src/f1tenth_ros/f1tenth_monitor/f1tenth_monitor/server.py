"""Loopback viewer: user actions initialize localization or control bag replay."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from urllib.parse import urlparse


class MonitorServer:
    def __init__(self, state, port=8765, on_initial=None, on_playback=None):
        self.state = state
        self.on_initial = on_initial
        self.on_playback = on_playback
        self.assets = Path(__file__).parent/'web'
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def send(self, code, content, mime='application/json; charset=utf-8'):
                self.send_response(code)
                self.send_header('Content-Type', mime)
                self.send_header('Content-Length', str(len(content)))
                self.send_header('Cache-Control', 'no-store')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'")
                self.end_headers()
                try:
                    self.wfile.write(content)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def respond(self, code, obj):
                self.send(code, json.dumps(obj, ensure_ascii=False, allow_nan=False).encode())

            def allowed_host(self):
                host = self.headers.get('Host', '').split(':')[0]
                return host in ('127.0.0.1', 'localhost')

            def do_GET(self):
                if not self.allowed_host():
                    return self.respond(403, {'error': 'Use localhost through an SSH tunnel.'})
                path = urlparse(self.path).path
                if path=='/api/state':
                    return self.respond(200, owner.state.snapshot())
                if path=='/api/map':
                    return self.respond(200, dict(owner.state.map.metadata,
                        source=owner.state.source, can_initialize=owner.on_initial is not None,
                        can_playback=owner.on_playback is not None))
                if path=='/map.png':
                    return self.send(200, owner.state.map.png, 'image/png')
                files = {'/': ('index.html', 'text/html; charset=utf-8'),
                         '/app.js': ('app.js', 'application/javascript; charset=utf-8'),
                         '/style.css': ('style.css', 'text/css; charset=utf-8')}
                if path not in files:
                    return self.respond(404, {'error': 'Not found'})
                file, mime = files[path]
                self.send(200, (owner.assets/file).read_bytes(), mime)

            def do_POST(self):
                origin = self.headers.get('Origin')
                expected = 'http://'+self.headers.get('Host', '')
                if (not self.allowed_host() or self.headers.get('X-Track-Monitor')!='1'
                        or (origin is not None and origin!=expected)):
                    return self.respond(403, {'error': 'Same-origin monitor request required.'})
                try:
                    size = int(self.headers.get('Content-Length', '0'))
                    if not 0<size<=4096:
                        raise ValueError('Invalid request length')
                    data = json.loads(self.rfile.read(size))
                    path = urlparse(self.path).path
                    if path=='/api/initialpose':
                        if owner.on_initial is None:
                            return self.respond(409, {'error': 'Position initialization is available only in live ROS mode.'})
                        x, y, yaw = [float(data[k]) for k in ('x', 'y', 'yaw')]
                        if not owner.state.map.valid_initial_pose(x, y, yaw):
                            raise ValueError('Choose a known free location inside the map.')
                        owner.on_initial(x, y, yaw)
                        return self.respond(200, {'ok': True, 'message': 'Initial pose sent; awaiting localization.'})
                    if path=='/api/clear_path':
                        owner.state.clear_path()
                        return self.respond(200, {'ok': True})
                    if path=='/api/playback' and owner.on_playback:
                        owner.on_playback(data)
                        return self.respond(200, {'ok': True})
                    return self.respond(404, {'error': 'Not found'})
                except (ValueError, KeyError, TypeError) as exc:
                    self.respond(400, {'error': str(exc)})
                except Exception:
                    self.respond(503, {'error': 'Monitor backend unavailable; check its terminal.'})

        self.http = ThreadingHTTPServer(('127.0.0.1', int(port)), Handler)
        self.http.daemon_threads = True
        self.thread = None

    @property
    def port(self):
        return self.http.server_address[1]

    def start(self):
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.http.shutdown()
        self.http.server_close()
        if self.thread:
            self.thread.join(timeout=2)
