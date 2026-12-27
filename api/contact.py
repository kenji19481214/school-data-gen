"""
POST /api/contact
Одной кнопкой: телефон + Activation ID + email.
Телефон и почта берутся независимо — если один упал, второй всё равно вернётся.
"""

from http.server import BaseHTTPRequestHandler
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (
    check_auth, cors_preflight, json_response,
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
        if not check_auth(headers):
            self._send(json_response({"ok": False, "error": "Unauthorized", "hint": "Передайте X-API-Key или X-Password"}, 401))
            return

        try:
            length = int(self.headers.get("Content-Length", 0))
            body = {}
            if length:
                body = json.loads(self.rfile.read(length))
            mode = body.get("mode", "code")

            errors = []
            phone = act_id = None
            mail = {}

            try:
                phone, act_id = get_phone_number()
            except Exception as e:
                errors.append(f"телефон: {e}")

            try:
                mail = get_temp_email(mode=mode)
                if not mail.get("ok") and "email" not in mail:
                    raise RuntimeError(mail.get("error", "Не удалось создать email"))
            except Exception as e:
                errors.append(f"email: {e}")
                mail = {}

            if not phone and not mail.get("email"):
                self._send(json_response({
                    "ok": False,
                    "error": "; ".join(errors) or "Не удалось получить ни телефон, ни email",
                }, 500))
                return

            data = {
                "ok": True,
                "phone": phone or "—",
                "activation_id": act_id or "—",
                "email": mail.get("email") or "—",
                "provider": mail.get("provider"),
                "mode": mode,
            }
            if errors:
                data["warnings"] = errors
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
