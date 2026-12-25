"""
POST /api/contact
Одной кнопкой: телефон + Activation ID + email.
"""

from http.server import BaseHTTPRequestHandler
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (
    check_password, cors_preflight, json_response,
    get_phone_number, get_temp_email,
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
        if not check_password(headers):
            self._send(json_response({"ok": False, "error": "Unauthorized"}, 401))
            return

        try:
            # читаем body (можно передать mode=code|link)
            length = int(self.headers.get("Content-Length", 0))
            body = {}
            if length:
                body = json.loads(self.rfile.read(length))
            mode = body.get("mode", "code")

            phone, act_id = get_phone_number()
            mail = get_temp_email(mode=mode)

            if not mail.get("ok") and "email" not in mail:
                raise RuntimeError(mail.get("error", "Не удалось создать email"))

            data = {
                "ok": True,
                "phone": phone,
                "activation_id": act_id,
                "email": mail.get("email"),
                "provider": mail.get("provider"),
                "mode": mode,
            }
            self._send(json_response(data))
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