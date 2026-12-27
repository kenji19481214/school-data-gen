"""
POST /api/wait-sms
Ждёт только SMS-код по activation_id.

Body: { "activation_id": "..." }
Таймаут из WAIT_TIMEOUT (по умолчанию 50 — запас до maxDuration 60).
"""

from http.server import BaseHTTPRequestHandler
import json
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (
    check_auth, cors_preflight, json_response,
    wait_sms_code,
)


class handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        resp = cors_preflight()
        self.send_response(resp["statusCode"])
        for k, v in resp["headers"].items():
            self.send_header(k, v)
        self.end_headers()

    def do_POST(self):
        headers = {k.lower(): v for k, v in self.headers.items()}
        if not check_auth(headers):
            self._send(json_response({
                "ok": False,
                "error": "Unauthorized",
                "hint": "Передайте X-API-Key или X-Password",
            }, 401))
            return

        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length)) if length else {}
            activation_id = body.get("activation_id")

            if not activation_id or activation_id == "—":
                self._send(json_response({
                    "ok": False,
                    "error": "Нужен activation_id",
                }, 400))
                return

            timeout = int(os.environ.get("WAIT_TIMEOUT", "50"))
            code = wait_sms_code(activation_id, timeout)

            self._send(json_response({
                "ok": True,
                "sms_code": code,
                "received": code is not None,
            }))
        except Exception as e:
            self._send(json_response({"ok": False, "error": str(e)}, 500))

    def _send(self, resp: dict):
        self.send_response(resp["statusCode"])
        for k, v in resp["headers"].items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(resp["body"].encode("utf-8"))

    def log_message(self, format, *args):
        pass
