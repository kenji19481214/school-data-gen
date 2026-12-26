"""
POST /api/generate
Возвращает основной комплект данных (без телефона и почты).
Каждый внешний сервис вызывается независимо — частичный успех лучше полного падения.
"""

from http.server import BaseHTTPRequestHandler
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (
    check_password, cors_preflight, json_response,
    get_one_school, get_one_snils, get_fio_pair,
    random_child_birthdate, random_parent_birthdate,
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

        errors = []
        school = {}
        snils = "—"
        parent = child = None

        # --- School ---
        try:
            school = get_one_school() or {}
        except Exception as e:
            errors.append(f"школа: {e}")

        # --- SNILS ---
        try:
            snils = get_one_snils()
        except Exception as e:
            errors.append(f"снилс: {e}")
            snils = "—"

        # --- FIO ---
        try:
            parent, child = get_fio_pair()
        except Exception as e:
            errors.append(f"фио: {e}")
            parent = child = None

        try:
            grade = school.get("class_no") or school.get("grade") or 1
            try:
                grade = int(grade)
            except (TypeError, ValueError):
                grade = 1
            school_name = school.get("short_name") or school.get("full_name") or "—"

            child_bd = random_child_birthdate(grade)
            parent_bd = random_parent_birthdate(child_bd)

            data = {
                "ok": True,
                "child_fio": child["fio"] if child else "—",
                "child_pol": child.get("pol", "—") if child else "—",
                "child_bd": child_bd.strftime("%d.%m.%Y"),
                "parent_fio": parent["fio"] if parent else "—",
                "parent_pol": parent.get("pol", "—") if parent else "—",
                "parent_bd": parent_bd.strftime("%d.%m.%Y"),
                "locality": str(school.get("locality", "—")),
                "snils": snils,
                "grade": str(grade),
                "school": str(school_name),
                "region": str(school.get("region", "—")),
                "address": str(school.get("address", "—")),
            }
            if errors:
                data["warnings"] = errors
            self._send(json_response(data))
        except Exception as e:
            self._send(json_response({
                "ok": False,
                "error": str(e),
                "warnings": errors,
            }, 500))

    def _send(self, resp: dict):
        self.send_response(resp["statusCode"])
        for k, v in resp["headers"].items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(resp["body"].encode("utf-8"))

    def log_message(self, format, *args):
        pass
