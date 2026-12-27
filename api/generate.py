"""
POST /api/generate
Возвращает основной комплект данных (без телефона и почты).
Внешние сервисы (школа / СНИЛС / ФИО) вызываются параллельно —
при холодном старте Render ждём max(трёх), а не сумму.
"""

from http.server import BaseHTTPRequestHandler
import concurrent.futures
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

        # --- Параллельно будим school / snils / fio ---
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            f_school = pool.submit(get_one_school)
            f_snils = pool.submit(get_one_snils)
            f_fio = pool.submit(get_fio_pair)

            try:
                school = f_school.result() or {}
            except Exception as e:
                errors.append(f"школа: {e}")
                school = {}

            try:
                snils = f_snils.result()
            except Exception as e:
                errors.append(f"снилс: {e}")
                snils = "—"

            try:
                parent, child = f_fio.result()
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

            oc_id = school.get("olympiad_city_id")
            oc_name = school.get("olympiad_city")

            data = {
                "ok": True,
                "child_fio": child["fio"] if child else "—",
                "child_pol": child.get("pol", "—") if child else "—",
                "child_bd": child_bd.strftime("%d.%m.%Y"),
                "parent_fio": parent["fio"] if parent else "—",
                "parent_pol": parent.get("pol", "—") if parent else "—",
                "parent_bd": parent_bd.strftime("%d.%m.%Y"),
                "locality": str(school.get("locality", "—")),
                "olympiad_city": str(oc_name) if oc_name else "—",
                "olympiad_city_id": oc_id if oc_id is not None else None,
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
