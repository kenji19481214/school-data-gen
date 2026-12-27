# data-panel

Внутренняя панель генерации тестовых данных.

Доступ только по паролю. Все ключи и адреса API — в Environment Variables.

## Безопасность

- Без `APP_PASSWORD` и без `API_KEY` API **полностью закрыт** (fail closed).
- UI: заголовок `X-Password`. API-клиенты: заголовок `X-API-Key`.
- Пароль сравнивается через `secrets.compare_digest`.
- CORS по умолчанию закрыт. Разрешается только если задан `ALLOWED_ORIGIN`.
- Заголовки `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`.
- Секреты не попадают в клиентский код.

## Структура

```
├── public/index.html
├── api/
│   ├── _lib.py
│   ├── generate.py      # профиль + телефон + email (одна пачка)
│   ├── contact.py       # только телефон + email (опционально)
│   ├── wait.py          # SMS + email параллельно
│   ├── wait_sms.py      # только SMS
│   └── wait_email.py    # только email
├── vercel.json
└── .env.example
```

## Деплой

1. GitHub → новый репозиторий → залить папку.
2. Vercel → New Project → Import.
3. Framework: **Other**.
4. Settings → Environment Variables — заполнить все обязательные.
5. Deploy.

## Environment Variables

| Name | Обязательно | Описание |
|------|-------------|----------|
| `SNILS_KEY` | да | Ключ SNILS |
| `SCHOOL_KEY` | да | Ключ School |
| `SMS_API_KEY` | да | Ключ SMS |
| `FIO_KEY` | да | Ключ FIO |
| `SNILS_BASE` | да | URL SNILS |
| `SCHOOL_URL` | да | URL School |
| `SMS_BASE` | да | URL SMS |
| `MAIL_BASE` | да | URL Mail |
| `FIO_BASE` | да | URL FIO |
| `APP_PASSWORD` | да* | Пароль UI (`X-Password`). Нужен APP_PASSWORD или API_KEY |
| `API_KEY` | да* | Ключ для программного доступа (`X-API-Key`) |
| `WAIT_TIMEOUT` | нет | Таймаут ожидания кодов (сек) |
| `ALLOWED_ORIGIN` | нет | Разрешённый CORS origin |
| `FIO_REG` / `FIO_RAYON` / `FIO_PUNKT` | нет | Параметры FIO |

## Кнопки

| Кнопка | Действие |
|--------|----------|
| Обновить всё | Профиль + телефон + email (одна пачка) |
| Только телефон + Email | Номер + Activation ID + email (без профиля) |
| Ждать SMS | Только SMS-код |
| Ждать Email | Только код/ссылка из письма |
| Ждать оба кода | SMS + email параллельно |
| Копировать всё | Всё в буфер |


## API (программный доступ)

Авторизация: заголовок `X-API-Key: <ключ>`  
(UI по-прежнему использует `X-Password`.)

### POST /api/generate

Первая пачка: профиль (школа, СНИЛС, ФИО) **+ телефон + email** параллельно.

Опционально body: `{ "mode": "code" }` или `"link"` (режим временной почты).

```bash
curl -s -X POST https://<your-app>.vercel.app/api/generate \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_KEY"
```

Успех (полный или частичный):

```json
{
  "ok": true,
  "partial": false,
  "services": {
    "school": {"ok": true, "error": null},
    "snils": {"ok": true, "error": null},
    "fio": {"ok": true, "error": null},
    "phone": {"ok": true, "error": null},
    "email": {"ok": true, "error": null}
  },
  "child_fio": "...",
  "child_pol": "...",
  "child_bd": "...",
  "parent_fio": "...",
  "parent_pol": "...",
  "parent_bd": "...",
  "locality": "Ольховое",
  "olympiad_city": "Луганск",
  "olympiad_city_id": 533,
  "school": "...",
  "region": "...",
  "address": "...",
  "snils": "...",
  "grade": "10",
  "phone": "+7900...",
  "activation_id": "12345678",
  "email": "user@example.com",
  "provider": "...",
  "mode": "code"
}
```

Все бэкенды спят → HTTP 503:

```json
{
  "ok": false,
  "error": "Все сервисы недоступны",
  "services": {"school": {"ok": false, "error": "..."}, "...": "..."},
  "hint": "Один или несколько бэкендов на Render ещё спят — повторите через 30–60 с"
}
```

### POST /api/wait-sms

Только SMS. Body: `{ "activation_id": "..." }`

```bash
curl -s -X POST https://<your-app>.vercel.app/api/wait_sms \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_KEY" \
  -d '{"activation_id":"12345678"}'
```

```json
{ "ok": true, "sms_code": "1234", "received": true }
```

### POST /api/wait-email

Только письмо. Body: `{ "email": "..." }`

```bash
curl -s -X POST https://<your-app>.vercel.app/api/wait_email \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_KEY" \
  -d '{"email":"user@example.com"}'
```

```json
{
  "ok": true,
  "mail_ok": true,
  "email_code": "5678",
  "email_link": "https://...",
  "email_subject": "...",
  "email_from": "..."
}
```

### POST /api/wait

SMS + email параллельно (как раньше). Body: `{ "activation_id": "...", "email": "..." }` — можно передать только одно поле.

### POST /api/contact

Только телефон + email (без профиля). Оставлен для совместимости; в новой схеме то же даёт `/api/generate`.
