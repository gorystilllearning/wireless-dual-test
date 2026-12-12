import socket, threading, time, struct, json, subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

lock = threading.Lock()
state = {}

def udp():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1024*1024)
        s.bind(('0.0.0.0', 8766))
        while True:
            data, addr = s.recvfrom(2048)
            if data.startswith(b'ECHO'):
                s.sendto(data, addr)
                continue
            if len(data)<12: continue
            token, seq = struct.unpack('!QI', data[:12])
            with lock:
                if token != state.get('token') or seq in state['seen']: continue
                state['seen'].add(seq)
                now = time.monotonic()
                if state['first'] is None: state['first'] = now
                state['last'] = now
                state['bytes'] += len(data)-12

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != '/start': self.send_error(404); return
        try: token = int(self.rfile.read(int(self.headers['Content-Length'])))
        except Exception: self.send_error(400); return
        with lock:
            state.clear(); state.update(token=token, seen=set(), bytes=0, first=None, last=None)
        self.reply({'ok':True})
    def do_GET(self):
        if self.path != '/result': self.send_error(404); return
        with lock:
            if not state: self.send_error(409); return
            first, last = state['first'], state['last']
            result = dict(token=state['token'], received=len(state['seen']), bytes=state['bytes'], duration=last-first if first is not None else 0)
        try:
            raw = subprocess.check_output(['./wifi_rssi'], text=True, timeout=3).strip()
            rssi = int(raw); result['rssi'] = rssi if -127 <= rssi < 0 else None
        except Exception: result['rssi'] = None
        self.reply(result)
    def reply(self, obj):
        b=json.dumps(obj).encode(); self.send_response(200); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)

if __name__ == '__main__':
    threading.Thread(target=udp, daemon=True).start()
    print('Wi-Fi receiver ready: TCP 8765 / UDP 8766', flush=True)
    ThreadingHTTPServer(('0.0.0.0',8765), Handler).serve_forever()
