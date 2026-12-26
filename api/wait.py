"""
POST /api/wait
Ждёт SMS-код и письмо (код + ссылку) параллельно.
Body: { "activation_id": "...", "email": "..." }
Таймаут берётся из WAIT_TIMEOUT (по умолчанию 90).
"""

from http.server import BaseHTTPRequestHandler
import json
import os
import concurrent.futures
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (
    check_password, cors_preflight, json_response,
    wait_sms_code, wait_email,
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
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length)) if length else {}

            activation_id = body.get("activation_id")
            email = body.get("email")

            if not activation_id and not email:
                self._send(json_response({"ok": False, "error": "Нужен activation_id или email"}, 400))
                return

            # На Hobby maxDuration ≈ 60 с. Берём запас, чтобы функция успела ответить.
            timeout = int(os.environ.get("WAIT_TIMEOUT", "55"))

            sms_code = None
            mail_result = None

            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                futures = {}
                if activation_id:
                    futures["sms"] = pool.submit(wait_sms_code, activation_id, timeout)
                if email:
                    futures["mail"] = pool.submit(wait_email, email, timeout)

                for name, fut in futures.items():
                    try:
                        result = fut.result(timeout=timeout + 20)
                        if name == "sms":
                            sms_code = result
                        else:
                            mail_result = result
                    except Exception as e:
                        if name == "mail":
                            mail_result = {"ok": False, "error": str(e)}

            data = {
                "ok": True,
                "sms_code": sms_code,
                "email_code": None,
                "email_link": None,
                "email_subject": None,
                "email_from": None,
                "mail_ok": False,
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