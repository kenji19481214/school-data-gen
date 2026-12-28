"""
POST /api/generate
Основной комплект данных + телефон + email.

Сначала параллельно: школа + СНИЛС + ФИО.
Телефон и email запрашиваются ТОЛЬКО если все три базовых сервиса ok.
Иначе номер/почта не тратятся.

Авторизация: X-Password (UI) или X-API-Key (API).

Ответ:
  ok=true  — есть хотя бы частично полезные данные
  ok=false — ничего не удалось
  services — статус каждого бэкенда
  contact_skipped — true, если тел/почту не брали из‑за базовых сервисов
  warnings — текстовые ошибки

Ожидание кодов:
  POST /api/wait_sms   { "activation_id": "..." }
  POST /api/wait_email { "email": "..." }
"""

from http.server import BaseHTTPRequestHandler
import concurrent.futures
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (
    check_auth, cors_preflight, json_response,
    get_one_school, get_one_snils, get_fio_pair,
    get_phone_number, get_temp_email,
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
        if not check_auth(headers):
            self._send(json_response({
                "ok": False,
                "error": "Unauthorized",
                "hint": "Передайте X-API-Key или X-Password",
            }, 401))
            return

        mode = "code"
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length:
                body = json.loads(self.rfile.read(length))
                mode = body.get("mode", "code") or "code"
        except Exception:
            mode = "code"

        services = {
            "school": {"ok": False, "error": None},
            "snils": {"ok": False, "error": None},
            "fio": {"ok": False, "error": None},
            "phone": {"ok": False, "error": None},
            "email": {"ok": False, "error": None},
        }
        school = {}
        snils = None
        parent = child = None
        phone = act_id = None
        mail = {}
        warnings = []
        contact_skipped = False

        # --- 1) Базовые сервисы параллельно ---
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            f_school = pool.submit(get_one_school)
            f_snils = pool.submit(get_one_snils)
            f_fio = pool.submit(get_fio_pair)

            try:
                school = f_school.result() or {}
                if not school:
                    raise RuntimeError("пустой ответ school API")
                services["school"]["ok"] = True
            except Exception as e:
                services["school"]["error"] = str(e)
                warnings.append(f"школа: {e}")
                school = {}

            try:
                snils = f_snils.result()
                if not snils:
                    raise RuntimeError("пустой СНИЛС")
                services["snils"]["ok"] = True
            except Exception as e:
                services["snils"]["error"] = str(e)
                warnings.append(f"снилс: {e}")
                snils = None

            try:
                parent, child = f_fio.result()
                if not parent and not child:
                    raise RuntimeError("пустой ответ FIO")
                services["fio"]["ok"] = True
            except Exception as e:
                services["fio"]["error"] = str(e)
                warnings.append(f"фио: {e}")
                parent = child = None

        base_ok = (
            services["school"]["ok"]
            and services["snils"]["ok"]
            and services["fio"]["ok"]
        )

        # --- 2) Тел + почта только если база полная ---
        if base_ok:
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                f_phone = pool.submit(get_phone_number)
                f_mail = pool.submit(get_temp_email, mode)

                try:
                    phone, act_id = f_phone.result()
                    if not phone:
                        raise RuntimeError("пустой номер")
                    services["phone"]["ok"] = True
                except Exception as e:
                    services["phone"]["error"] = str(e)
                    warnings.append(f"телефон: {e}")
                    phone = act_id = None

                try:
                    mail = f_mail.result() or {}
                    if not mail.get("email") and not mail.get("ok"):
                        raise RuntimeError(mail.get("error", "Не удалось создать email"))
                    if not mail.get("email"):
                        raise RuntimeError("пустой email")
                    services["email"]["ok"] = True
                except Exception as e:
                    services["email"]["error"] = str(e)
                    warnings.append(f"email: {e}")
                    mail = {}
        else:
            contact_skipped = True
            skip_msg = "телефон и email не запрошены: сначала нужны школа + СНИЛС + ФИО"
            services["phone"]["error"] = "skipped"
            services["email"]["error"] = "skipped"
            warnings.append(skip_msg)

        any_ok = any(s["ok"] for s in services.values())
        if not any_ok:
            self._send(json_response({
                "ok": False,
                "error": "Все сервисы недоступны",
                "services": services,
                "contact_skipped": contact_skipped,
                "warnings": warnings,
                "hint": "Один или несколько бэкендов на Render ещё спят — повторите через 30–60 с",
            }, 503))
            return

        try:
            grade = school.get("class_no") or school.get("grade") or 1
            try:
                grade = int(grade)
            except (TypeError, ValueError):
                grade = 1
            school_name = school.get("short_name") or school.get("full_name") or "—"

            if services["fio"]["ok"] and child is not None:
                child_bd = random_child_birthdate(grade)
                parent_bd = random_parent_birthdate(child_bd)
                child_fio = child.get("fio", "—") if child else "—"
                child_pol = child.get("pol", "—") if child else "—"
                parent_fio = parent.get("fio", "—") if parent else "—"
                parent_pol = parent.get("pol", "—") if parent else "—"
                child_bd_s = child_bd.strftime("%d.%m.%Y")
                parent_bd_s = parent_bd.strftime("%d.%m.%Y")
            else:
                child_fio = parent_fio = child_pol = parent_pol = "—"
                child_bd_s = parent_bd_s = "—"

            oc_id = school.get("olympiad_city_id")
            oc_name = school.get("olympiad_city")

            data = {
                "ok": True,
                "partial": not all(s["ok"] for s in services.values()),
                "contact_skipped": contact_skipped,
                "services": services,
                "child_fio": child_fio,
                "child_pol": child_pol,
                "child_bd": child_bd_s,
                "parent_fio": parent_fio,
                "parent_pol": parent_pol,
                "parent_bd": parent_bd_s,
                "locality": str(school.get("locality", "—")) if services["school"]["ok"] else "—",
                "olympiad_city": str(oc_name) if oc_name else "—",
                "olympiad_city_id": oc_id if oc_id is not None else None,
                "snils": snils if snils else "—",
                "grade": str(grade) if services["school"]["ok"] else "—",
                "school": str(school_name) if services["school"]["ok"] else "—",
                "region": str(school.get("region", "—")) if services["school"]["ok"] else "—",
                "address": str(school.get("address", "—")) if services["school"]["ok"] else "—",
                "phone": phone or "—",
                "activation_id": act_id or "—",
                "email": mail.get("email") or "—",
                "provider": mail.get("provider"),
                "mode": mode,
            }
            if warnings:
                data["warnings"] = warnings
            if contact_skipped:
                data["hint"] = (
                    "Повторите запрос: школа/СНИЛС/ФИО на Render могли спать. "
                    "Номер и почта будут выданы только когда все три ok."
                )
            self._send(json_response(data))
        except Exception as e:
            self._send(json_response({
                "ok": False,
                "error": str(e),
                "services": services,
                "contact_skipped": contact_skipped,
                "warnings": warnings,
            }, 500))

    def _send(self, resp: dict):
        self.send_response(resp["statusCode"])
        for k, v in resp["headers"].items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(resp["body"].encode("utf-8"))

    def log_message(self, format, *args):
        pass
