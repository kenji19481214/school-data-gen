"""
Общая библиотека для всех API-функций.
Ключи берутся только из Environment Variables.
"""

import json
import os
import random
import secrets
import time
import urllib.error
import urllib.request
from datetime import date
from urllib.parse import quote, urlencode


# ---------- helpers ----------

def env(key: str, default: str = None) -> str:
    val = os.environ.get(key, default)
    if val is None:
        raise RuntimeError(f"Environment variable {key} is not set")
    return val


def call(method: str, url: str, key: str = None, body: dict = None, timeout: int = 90):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "User-Agent": "data-generator/1.0"}
    if key:
        headers["X-API-Key"] = key
    req = urllib.request.Request(url, method=method, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def call_text(url: str, timeout: int = 90) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "data-generator/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode().strip()


def _cors_headers() -> dict:
    """
    CORS: по умолчанию закрыт.
    Если задан ALLOWED_ORIGIN — разрешаем только его.
    Для same-origin (фронт и API на одном домене Vercel) CORS почти не нужен.
    """
    origin = os.environ.get("ALLOWED_ORIGIN", "").strip()
    h = {
        "Access-Control-Allow-Headers": "Content-Type, X-Password, X-API-Key",
        "Access-Control-Allow-Methods": "POST, OPTIONS",
    }
    if origin:
        h["Access-Control-Allow-Origin"] = origin
        h["Vary"] = "Origin"
    return h


def json_response(data: dict, status: int = 200):
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }
    headers.update(_cors_headers())
    return {
        "statusCode": status,
        "headers": headers,
        "body": json.dumps(data, ensure_ascii=False),
    }


def _safe_eq(a: str, b: str) -> bool:
    try:
        return secrets.compare_digest(a, b)
    except Exception:
        return False


def check_password(headers: dict) -> bool:
    """
    Проверка пароля из заголовка X-Password (для HTML-панели).
    Если APP_PASSWORD не задан — доступ закрыт (fail closed).
    """
    expected = os.environ.get("APP_PASSWORD", "")
    if not expected:
        return False
    got = headers.get("x-password") or headers.get("X-Password") or ""
    if not got:
        return False
    return _safe_eq(got, expected)


def check_api_key(headers: dict) -> bool:
    """
    Проверка API-ключа из заголовка X-API-Key (для программного доступа).
    Ключ задаётся в env API_KEY. Без ключа в env — этот способ закрыт.
    """
    expected = os.environ.get("API_KEY", "")
    if not expected:
        return False
    got = headers.get("x-api-key") or headers.get("X-API-Key") or ""
    if not got:
        return False
    return _safe_eq(got, expected)


def check_auth(headers: dict) -> bool:
    """
    Доступ разрешён, если подошёл либо X-Password (UI), либо X-API-Key (API).
    """
    return check_password(headers) or check_api_key(headers)


def cors_preflight():
    headers = _cors_headers()
    return {
        "statusCode": 204,
        "headers": headers,
        "body": "",
    }


# ---------- SNILS ----------

def format_snils(n: int) -> str:
    d = f"{int(n):09d}"
    s = sum(int(ch) * (9 - i) for i, ch in enumerate(d))
    if s < 100:
        c = s
    elif s <= 101:
        c = 0
    else:
        c = s % 101
        if c >= 100:
            c = 0
    return f"{d[:3]}-{d[3:6]}-{d[6:]} {c:02d}"


def get_one_snils() -> str:
    base = env("SNILS_BASE")
    key = env("SNILS_KEY")
    job = call("POST", f"{base}/v1/jobs", key, {"kind": "batch", "count": 1})
    job_id = job["job_id"]
    while True:
        r = call("GET", f"{base}/v1/jobs/{job_id}", key)
        if r["status"] not in ("queued", "running"):
            break
        time.sleep(0.4)
    return format_snils(r["codes"][0])


# ---------- School ----------

def get_one_school() -> dict:
    url = env("SCHOOL_URL")
    key = env("SCHOOL_KEY")
    rows = call("POST", url, key, {"n": 1})
    return rows[0]


# ---------- FIO ----------

def get_fio_pair() -> tuple:
    base = env("FIO_BASE")
    key = env("FIO_KEY")
    reg = env("FIO_REG", "93")
    rayon = env("FIO_RAYON", "амвросиевский")
    punkt = env("FIO_PUNKT", "благодатное")

    url = f"{base}/pair?reg={quote(str(reg))}&rayon={quote(rayon)}&punkt={quote(punkt)}"
    req = urllib.request.Request(url, method="POST", headers={
        "X-API-Key": key,
        "User-Agent": "data-generator/1.0",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)

    parent = child = None
    for item in data:
        if item.get("role") == "родитель":
            parent = item
        elif item.get("role") == "ребенок":
            child = item
    return parent, child


# ---------- Dates ----------

def random_day(year: int, month: int) -> int:
    if month == 2:
        return random.randint(1, 29 if year % 4 == 0 else 28)
    if month in (4, 6, 9, 11):
        return random.randint(1, 30)
    return random.randint(1, 31)


def random_child_birthdate(grade: int):
    today = date.today()
    age = grade + 6 + random.choice([-1, 0, 0, 0, 1])
    year = today.year - age
    month = random.randint(1, 12)
    return date(year, month, random_day(year, month))


def random_parent_birthdate(child_bd: date):
    gap = random.randint(20, 42)
    year = child_bd.year - gap
    month = random.randint(1, 12)
    return date(year, month, random_day(year, month))


# ---------- Phone / SMS ----------

def get_phone_number() -> tuple:
    base = env("SMS_BASE")
    key = env("SMS_API_KEY")
    # Ключ в query — ограничение API SMS-сервиса. Уходит только с сервера Vercel.
    url = f"{base}?api_key={key}&action=getNumberV2&service=ot&country=0"
    r = call_text(url)
    j = json.loads(r)
    return j["phoneNumber"], j["activationId"]


def wait_sms_code(activation_id: str, max_wait: int = 60) -> str | None:
    """
    Поллинг SMS. Интервал 3 с — быстрее ловит код, укладываемся в maxDuration Vercel.
    """
    base = env("SMS_BASE")
    key = env("SMS_API_KEY")
    start = time.time()
    while time.time() - start < max_wait:
        url = f"{base}?api_key={key}&action=getStatus&id={activation_id}"
        try:
            status = call_text(url, timeout=12)
        except Exception:
            status = ""
        if status.startswith("STATUS_OK:"):
            return status.split(":", 1)[1]
        if status.startswith("STATUS_CANCEL") or status == "NO_ACTIVATION":
            return None
        time.sleep(3)
    return None


# ---------- Mail ----------

def get_temp_email(mode: str = "code") -> dict:
    base = env("MAIL_BASE")
    url = f"{base}/mail/create?mode={mode}"
    r = call_text(url)
    return json.loads(r)


def wait_email(email: str, timeout_s: int = 55) -> dict:
    """
    Ждёт письмо через mailbot. timeout_s должен быть меньше maxDuration Vercel,
    чтобы функция успела вернуть ответ, а не оборвалась посередине.

    Mailbot при отсутствии письма отвечает HTTP 404 с JSON:
      {"ok": false, "email": "...", "count": 0, "error": "письмо не пришло за N с"}
    """
    base = env("MAIL_BASE")
    params = urlencode({
        "email": email,
        "timeout_s": timeout_s,
        "which": "any",
    })
    url = f"{base}/mail/get?{params}"
    try:
        r = call_text(url, timeout=timeout_s + 12)
        return json.loads(r)
    except urllib.error.HTTPError as e:
        # 404 = письмо не пришло (штатный ответ mailbot) — читаем тело
        body = ""
        try:
            body = e.read().decode().strip()
        except Exception:
            pass
        if body:
            try:
                data = json.loads(body)
                if isinstance(data, dict):
                    data.setdefault("ok", False)
                    if not data.get("error"):
                        data["error"] = f"письмо не пришло за {timeout_s} с"
                    return data
            except Exception:
                pass
            return {"ok": False, "error": body or f"HTTP {e.code}"}
        if e.code == 404:
            return {"ok": False, "error": f"письмо не пришло за {timeout_s} с", "count": 0}
        return {"ok": False, "error": f"HTTP Error {e.code}: {e.reason}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}
