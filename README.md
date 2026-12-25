# data-panel

Внутренняя панель генерации тестовых данных.

Доступ только по паролю. Все ключи и адреса API — в Environment Variables.

## Безопасность

- Без `APP_PASSWORD` API **полностью закрыт** (fail closed).
- Пароль сравнивается через `secrets.compare_digest`.
- CORS по умолчанию закрыт. Разрешается только если задан `ALLOWED_ORIGIN`.
- Заголовки `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`.
- Секреты не попадают в клиентский код.

## Структура

```
├── public/index.html
├── api/
│   ├── _lib.py
│   ├── generate.py
│   ├── contact.py
│   └── wait.py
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
| `APP_PASSWORD` | да | Пароль входа (без него API закрыт) |
| `WAIT_TIMEOUT` | нет | Таймаут ожидания кодов (сек) |
| `ALLOWED_ORIGIN` | нет | Разрешённый CORS origin |
| `FIO_REG` / `FIO_RAYON` / `FIO_PUNKT` | нет | Параметры FIO |

## Кнопки

| Кнопка | Действие |
|--------|----------|
| Обновить всё | Основной комплект данных |
| Телефон + Email | Номер + Activation ID + email |
| Ждать коды | SMS-код + код/ссылка из письма |
| Копировать всё | Всё в буфер |
