"""
POST /api/wait-email
Ждёт только письмо (код / ссылку) по email.

Body: { "email": "..." }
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
    wait_email,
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
            email = body.get("email")

            if not email or email == "—":
                self._send(json_response({
                    "ok": False,
                    "error": "Нужен email",
                }, 400))
                return

            timeout = int(os.environ.get("WAIT_TIMEOUT", "50"))
            mail_result = wait_email(email, timeout)

            data = {
                "ok": True,
                "mail_ok": False,
                "email_code": None,
                "email_link": None,
                "email_subject": None,
                "email_from": None,
            }

            if mail_result and mail_result.get("ok"):
                data["mail_ok"] = True
                data["email_code"] = mail_result.get("code")
                data["email_link"] = mail_result.get("link")
                data["email_subject"] = mail_result.get("subject")
                data["email_from"] = mail_result.get("from")
            elif mail_result:
                data["mail_error"] = mail_result.get("error", "письмо не пришло")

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
