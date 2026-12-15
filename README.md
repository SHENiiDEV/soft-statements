# soft-statements

Веб-генератор выписок для 12 банков: Chase UK, Citadele, Halifax, HSBC, ING, LHV,
Lloyds, NatWest, Revolut, Starling, Swedbank и Wise.

В репозитории есть исходные движки, шрифты, графические ресурсы и по одному
синтетическому JSON/PDF-примеру для каждого банка. Личные выписки и секреты в Git не входят.

Страна выбирается из доступных вариантов шаблона: Citadele — LT/LV, Swedbank — EE/LV,
остальные банки — страна их установленного шаблона. Неподдерживаемые сочетания
отклоняются сервером. В Swedbank LV язык латышский, в EE — английский.

Форма показывает реквизиты выбранного варианта: обязательный персональный код
Swedbank и код/номер документа Citadele, необязательный тип счёта Citadele,
регистрационный код LHV/ING, номер счёта и sort code британских шаблонов.
Это требования и возможности наших шаблонов, а не юридические требования банков.
Citadele LT использует исходный альбомный макет, LV — отдельный портретный макет
612 × 792 с объединёнными деталями операции и общей колонкой сумм со знаком.
В латвийском варианте на каждой странице
внизу постоянно выводится «ТЕСТОВЫЙ ОБРАЗЕЦ», без центрального водяного знака.
Его публичный пример синтетический.

Приватные каталоги реальных покупок храните отдельно в
`private-samples/transaction-library/<страна продавца>/`. Страна счёта и страна
продавца — разные признаки: покупки с кодом EE/FI/SE и другими кодами не должны
попадать в LV. Исходные операции и их суммы не публикуются вместе с кодом.

## Ubuntu + Nginx: statements.soft-projects.io

Для сервера с Nginx и каталогом `/var/www/statements.soft-projects.io` используйте
[отдельную инструкцию](deploy/ubuntu-nginx.md). В комплекте готовы конфиги домена,
HTTPS, обновления сертификата и `.env`. Приложение работает напрямую в Python venv,
Gunicorn запускается через systemd. Docker для этого варианта не нужен.

## Альтернативный запуск в Docker

Нужен Linux-сервер с Docker Engine и Docker Compose.

```bash
git clone https://github.com/SHENiiDEV/soft-statements.git
cd soft-statements
cp .env.example .env
```

Заполните `.env`:

```dotenv
DEMO_USER=your-login
DEMO_PASSWORD=your-long-password
SECRET_KEY=your-random-secret-at-least-32-characters
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
WEB_WORKERS=2
```

Создать случайный `SECRET_KEY`:

```bash
python3 -c 'import secrets; print(secrets.token_hex(32))'
```

```bash
mkdir -p private-samples
docker compose up -d --build
docker compose logs -f web
```

Приложение доступно на **127.0.0.1:5050** сервера. Для внешнего доступа используйте
свой HTTPS reverse proxy или комплектный Caddy ниже. Flask development server в Docker
не используется: приложение запускается через Gunicorn с двумя отдельными процессами.
Серверный режим отказывается запускаться без логина, пароля и постоянного секрета сессий.
Ключ OpenAI необязателен: без него доступна локальная генерация операций.

## Домен и автоматический HTTPS

Направьте DNS домена на сервер и откройте порты 80/443. Добавьте в `.env`:

```dotenv
DOMAIN=statements.example.com
COOKIE_SECURE=1
```

```bash
docker compose -f compose.yaml -f compose.https.yaml up -d --build
```

Caddy выдаст TLS-сертификат и перенаправит запросы в приложение. Если HTTPS завершает
ваш существующий reverse proxy, достаточно основного compose и `COOKIE_SECURE=1`.
Логин и пароль задаются через `DEMO_USER` / `DEMO_PASSWORD` в `.env`. После их изменения
выполните `docker compose up -d --force-recreate web`.

## Данные и резервная копия

SQLite хранит документы и версии редактора в Docker volume `statements-data`.
Документы сохраняются при перезапуске и доступны всем рабочим процессам. Даже при общем
логине разные браузерные сессии имеют отдельные документы. При выходе из аккаунта или
удалении cookie прежняя сессия становится недоступна через интерфейс. Не запускайте
`docker compose down -v`, если хотите сохранить данные.

Приватные примеры можно отдельно скопировать на сервер:

```text
private-samples/
  chase/your-example.json
  chase/your-example.pdf
  citadele/your-example.json
  lhv/your-example.json
```

Используйте идентификаторы банков из списка выше в нижнем регистре. Папка подключается
в контейнер только для чтения и исключена из Git/Docker-образа. JSON должен соответствовать
формату движка банка. Для редактирования PDF-примера с пересчётом нужен JSON с тем же именем.

Для резервной копии работающего хранилища используйте SQLite backup API:

```bash
docker compose exec web python -c "import sqlite3; src=sqlite3.connect('/data/statements.sqlite3'); dst=sqlite3.connect('/data/backup.sqlite3'); src.backup(dst); dst.close(); src.close()"
docker compose cp web:/data/backup.sqlite3 ./backup.sqlite3
```

## Редактор данных

1. Создайте выписку или соберите её из JSON-примера.
2. Нажмите **Редактировать документ** / **Редактировать данные**.
3. Измените реквизиты или операции во вкладках **Реквизиты**, **Операции**, **JSON**.
4. Нажмите **Применить изменения**.

Сервер пересчитывает приход, расход и каждый остаток через Decimal, затем повторно
собирает PDF исходным движком банка. Шрифты и вёрстка остаются у исходного шаблона.
Доступны добавление, дублирование и удаление операций, отмена последних восьми сохранений,
скачивание согласованных PDF и JSON. Исходные файлы примеров не перезаписываются.
PDF без исходного JSON можно посмотреть и скачать; редактор не угадывает его финансовые данные.

## Локальный запуск без Docker

Python 3.13, Node.js/npm и wkhtmltopdf 0.12.6.1 с **patched Qt**.

```bash
python3 -m venv demo-bank/.venv
demo-bank/.venv/bin/pip install -r demo-bank/requirements.txt
npm ci --prefix swedbank-statement --ignore-scripts
cp demo-bank/.env.example demo-bank/.env
demo-bank/.venv/bin/python demo-bank/app.py
```

Откройте http://127.0.0.1:5050. В локальном `.env.example` указан демонстрационный вход;
для сервера используйте корневой `.env.example` со своими реквизитами.

## Проверки и обновление

```bash
docker compose run --rm -e APP_ENV=development -e STATEMENTS_DB=/tmp/test.sqlite3 web python -m pytest demo-bank -q
git pull
docker compose up -d --build
```

GitHub Actions собирает Linux-образ и проверяет все 12 движков, пересчёт сумм,
шрифты, JSON/PDF-редактор, вход и изоляцию сессий. Образ включает Node.js и официальный
wkhtmltopdf с patched Qt для сохранения шапок и подвалов Swedbank на Linux.
