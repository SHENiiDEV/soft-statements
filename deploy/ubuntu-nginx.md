# Ubuntu + Nginx + systemd (без Docker): statements.soft-projects.io

Рабочий каталог: **`/var/www/statements.soft-projects.io`**.
Схема: **HTTPS → Nginx → 127.0.0.1:5050 → Gunicorn / Python venv**.
Служба systemd: `statements.service`. Данные: `/var/lib/statements/statements.sqlite3`.
Docker и Compose для этой установки не нужны. Команды выполняйте через SSH под
пользователем с sudo; код и зависимости устанавливаются этим пользователем, приложение
работает от отдельного пользователя `statements`. Проверено в CI на Ubuntu 22.04 и 24.04 (amd64).

## 1. Подготовка Ubuntu и DNS

Используйте **Ubuntu 22.04 или 24.04 LTS**, архитектура **amd64 или arm64**.
Скрипт установки поддерживает эти версии; arm64-пакет доступен у производителя,
но нативный CI запускается на amd64. Для небольшой нагрузки ориентируйтесь на
2 vCPU и 2 ГБ RAM; это начальная оценка, а не результат нагрузочного теста.

Добавьте DNS-запись **A** для `statements.soft-projects.io`, направленную на IPv4 сервера.
Если есть запись **AAAA**, она должна вести на работающий IPv6 этого же сервера.
Снаружи должны быть доступны TCP-порты **80 и 443**.

```bash
sudo apt-get update
sudo apt-get install -y git nginx certbot openssl
sudo systemctl enable --now nginx
```

## 2. Код и .env

Для нового пустого каталога:

```bash
sudo install -d -o "$(id -un)" -g "$(id -gn)" /var/www/statements.soft-projects.io
git clone https://github.com/SHENiiDEV/soft-statements.git /var/www/statements.soft-projects.io
cd /var/www/statements.soft-projects.io
cp deploy/native.env.example .env
chmod 600 .env
nano .env
```

Обязательно заполните:

```dotenv
DEMO_USER=your-login
DEMO_PASSWORD="your-long-password"
SECRET_KEY=your-random-secret-at-least-32-characters
OPENAI_API_KEY=
```

Создать случайный секрет сессий:

```bash
python3 -c 'import secrets; print(secrets.token_hex(32))'
```

В образце уже выставлены `COOKIE_SECURE=1`, `TRUST_PROXY=1`, `WEB_WORKERS=2`.
Для пароля со спецсимволами используйте двойные кавычки; сам файл читает systemd.
Не выполняйте `source .env`: файл не является shell-скриптом. Сохраните один и тот же `SECRET_KEY` при
обновлениях: он нужен для действующих сессий. Ключ OpenAI необязателен;
без него работает локальный генератор. Файл `.env` остаётся только на сервере.

## 3. Зависимости и запуск приложения

```bash
cd /var/www/statements.soft-projects.io
sudo sh deploy/install-runtime-ubuntu.sh
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -r demo-bank/requirements.txt
npm ci --prefix swedbank-statement --omit=dev --ignore-scripts
mkdir -p private-samples
```

Скрипт ставит Python, шрифты, Node.js 22 из NodeSource и официальный пакет
wkhtmltox **0.12.6.1-3 с patched Qt**. Он добавляет apt-репозиторий NodeSource.
На Ubuntu 24.04 используется совместимый пакет wkhtmltox для Jammy; эта установка
и генерация PDF проверяются в CI. Не заменяйте его обычным `apt install wkhtmltopdf`:
Swedbank использует HTML-колонтитулы из patched Qt.

Проверить зависимости:

```bash
node --version
wkhtmltopdf --version
.venv/bin/gunicorn --version
```

У wkhtmltopdf в версии должно присутствовать **`with patched qt`**.

Создайте системного пользователя один раз:

```bash
id statements >/dev/null 2>&1 || sudo useradd --system --user-group --home-dir /var/lib/statements --shell /usr/sbin/nologin statements
sudo install -m 644 deploy/statements.service /etc/systemd/system/statements.service
sudo systemctl daemon-reload
sudo systemctl enable --now statements
sudo systemctl status statements --no-pager
curl --fail --retry 10 --retry-connrefused --retry-delay 1 http://127.0.0.1:5050/healthz
```

Ожидаемый ответ: `{"status":"ok"}`. systemd создаёт `/var/lib/statements` с владельцем
`statements`, запускает два процесса Gunicorn и перезапускает службу при сбое.
Приложение слушает только `127.0.0.1:5050`; браузерные сессии предназначены для HTTPS.
Служба читает код и ресурсы, пишет базу в `/var/lib/statements`, временные PDF — в
изолированный `/tmp`. Пользователю `statements` нужен доступ чтения к каталогу проекта;
обычные каталоги 755 и файлы 644 подходят. `.env` может оставаться 600: его читает systemd.

Логи приложения:

```bash
sudo journalctl -u statements -n 100 --no-pager
sudo journalctl -u statements -f
```

## 4. Первый HTTP-конфиг для выпуска сертификата

Если сертификат для домена уже есть по стандартному пути Let’s Encrypt,
можно сразу перейти к шагу 6. Иначе:

```bash
cd /var/www/statements.soft-projects.io
sudo install -d -m 755 /var/lib/letsencrypt/.well-known/acme-challenge
sudo install -d -m 755 /etc/nginx/snippets
sudo install -m 644 deploy/nginx-http.conf /etc/nginx/sites-available/statements.soft-projects.io
sudo ln -sfn /etc/nginx/sites-available/statements.soft-projects.io /etc/nginx/sites-enabled/statements.soft-projects.io
sudo nginx -t
sudo systemctl reload nginx
```

Конфигурация добавляется отдельным файлом для этого домена. На время установки по HTTP
доступна только проверка владения доменом; остальные запросы получают 503.
Каталог проекта не используется как статический web root.

## 5. Сертификат Let’s Encrypt

Когда DNS уже направлен на сервер:

```bash
sudo certbot certonly --webroot \
  --webroot-path /var/lib/letsencrypt \
  --cert-name statements.soft-projects.io \
  -d statements.soft-projects.io
```

Certbot запросит контактный email и подтверждение условий использования.
Сертификат появится в `/etc/letsencrypt/live/statements.soft-projects.io/`.

## 6. Включение HTTPS

```bash
cd /var/www/statements.soft-projects.io
sudo install -d -m 755 /var/lib/letsencrypt/.well-known/acme-challenge /etc/nginx/snippets
sudo install -m 644 deploy/nginx-proxy.conf /etc/nginx/snippets/statements-proxy.conf
sudo install -m 644 deploy/nginx.conf /etc/nginx/sites-available/statements.soft-projects.io
sudo ln -sfn /etc/nginx/sites-available/statements.soft-projects.io /etc/nginx/sites-enabled/statements.soft-projects.io
sudo nginx -t
sudo systemctl reload nginx
```

Откройте **https://statements.soft-projects.io/** и войдите с логином и паролем из `.env`.
Обычный HTTP теперь перенаправляется на HTTPS. Конфиг передаёт схему и IP через один
доверенный proxy, разрешает JSON до 2 МБ и ждёт генерацию до 210 секунд.
Для POST-запросов входа включён лимит по IP: 5 в минуту с кратковременным запасом 10.

Проверки:

```bash
curl -I http://statements.soft-projects.io/
curl -I https://statements.soft-projects.io/login
curl --fail https://statements.soft-projects.io/healthz
```

Ожидаются соответственно **308**, **200** и `{"status":"ok"}`.

## 7. Автоматическое продление сертификата

```bash
cd /var/www/statements.soft-projects.io
sudo install -d -m 755 /etc/letsencrypt/renewal-hooks/deploy
sudo install -m 755 deploy/renew-nginx.sh /etc/letsencrypt/renewal-hooks/deploy/soft-statements-nginx.sh
sudo systemctl enable --now certbot.timer
sudo certbot renew --dry-run
```

После успешного продления hook проверяет конфигурацию и перезагружает Nginx.
HTTP challenge остаётся доступен на порту 80 после включения HTTPS.

## 8. Обновление приложения

```bash
cd /var/www/statements.soft-projects.io
git pull --ff-only
.venv/bin/pip install -r demo-bank/requirements.txt
npm ci --prefix swedbank-statement --omit=dev --ignore-scripts
sudo install -m 644 deploy/statements.service /etc/systemd/system/statements.service
sudo systemctl daemon-reload
sudo systemctl restart statements
curl --fail --retry 10 --retry-connrefused --retry-delay 1 http://127.0.0.1:5050/healthz
```

Обновление зависимостей и перезапуск дают краткую паузу в работе. Если изменены
файлы Nginx, повторите шаг 6. После смены пароля или ключа OpenAI:

```bash
cd /var/www/statements.soft-projects.io
nano .env
sudo systemctl restart statements
```

Сохраняйте `SECRET_KEY` между обновлениями. База вне каталога Git и остаётся при
обновлении кода и перезапуске службы.

## 9. Резервная копия и приватные примеры

Согласованная копия работающей SQLite-базы через backup API:

```bash
sudo install -d -m 700 /var/backups/statements
sudo python3 - <<'PYTHON'
import datetime, sqlite3, os
path='/var/backups/statements/statements-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.sqlite3'
os.umask(0o077)
src=sqlite3.connect('file:/var/lib/statements/statements.sqlite3?mode=ro', uri=True)
dst=sqlite3.connect(path)
src.backup(dst)
dst.close()
src.close()
print(path)
PYTHON
```

Храните резервную копию `.env` отдельно с ограниченным доступом и копируйте резервные
данные с сервера. Для восстановления остановите `statements`, замените SQLite-базу
резервной копией, удалите оставшиеся файлы `statements.sqlite3-wal` и
`statements.sqlite3-shm`, назначьте владельца `statements:statements`, режим 600,
затем запустите службу. Не заменяйте базу во время работы приложения.

Приватные JSON/PDF-примеры переносите отдельно в `private-samples/<bank-id>/`.
Дайте пользователю `statements` права чтения на приватные файлы.
`.env` и личные выписки исключены из Git.
Примеры в репозитории синтетические.

Документация: [Nginx proxy](https://nginx.org/en/docs/http/ngx_http_proxy_module.html),
[Certbot webroot и обновление](https://eff-certbot.readthedocs.io/en/stable/using.html#webroot).

## 10. Диагностика

```bash
sudo systemctl status statements nginx --no-pager
sudo journalctl -u statements -n 100 --no-pager
sudo tail -n 100 /var/log/nginx/statements.soft-projects.io.error.log
sudo nginx -t
ss -ltn | grep ':5050'
```

- **502:** проверьте службу, журнал и ответ `/healthz` на loopback.
- **Ошибка сертификата:** проверьте DNS, порты 80/443 и `sudo certbot certificates`.
- **Вход возвращает обратно на логин:** используйте HTTPS, проверьте `.env` и выполните restart.
- **Swedbank не генерируется:** проверьте `node --version`, `wkhtmltopdf --version` и npm-зависимости.
- **Permission denied:** проверьте чтение каталога кода и приватных примеров пользователем `statements`.

Если UFW уже включён, разрешите веб-трафик: `sudo ufw allow 'Nginx Full'`.
Порт 5050 наружу открывать не нужно. Если SSH использует нестандартный порт,
сохраните его существующее разрешение; не меняйте firewall вслепую.

## Каталог операций: перенос приватной базы

`git pull` переносит код. Локальные банковские отчёты и каталог в Git не публикуются.
Без отдельного переноса каталог на сервере будет содержать только доступные там
исходники и публичные демонстрационные примеры.

На локальном компьютере из папки проекта соберите согласованную SQLite-копию:

```bash
demo-bank/.venv/bin/python scripts/build_transaction_catalog.py \
  --export private-samples/catalog-export/transaction_catalog.sqlite3
scp private-samples/catalog-export/transaction_catalog.sqlite3 \
  YOUR_SSH_USER@YOUR_SERVER:/tmp/statements-catalog-import.sqlite3
```

На сервере обновите код и установите базу в приватный каталог состояния.
Если база уже существует, сначала сохраните резервную копию. Во время замены
служба остановлена, поэтому SQLite WAL не конфликтует с новым файлом:

```bash
cd /var/www/statements.soft-projects.io
git pull --ff-only
sudo systemctl stop statements
sudo install -d -o statements -g statements -m 700 /var/lib/statements
sudo python3 - <<'PY'
from pathlib import Path
import sqlite3
p=Path('/var/lib/statements/transaction_catalog.sqlite3')
if p.exists():
    with sqlite3.connect(p) as src,sqlite3.connect(str(p)+'.before-import') as dst:
        src.backup(dst)
    p.unlink()
for suffix in ('-wal','-shm'):
    Path(str(p)+suffix).unlink(missing_ok=True)
PY
sudo install -o statements -g statements -m 600 \
  /tmp/statements-catalog-import.sqlite3 /var/lib/statements/transaction_catalog.sqlite3
sudo rm /tmp/statements-catalog-import.sqlite3
sudo systemctl start statements
sudo systemctl status statements --no-pager
curl --fail http://127.0.0.1:5050/healthz
```

По умолчанию приложение найдёт каталог рядом с `STATEMENTS_DB`. Если путь изменён,
добавьте `TRANSACTION_CATALOG_DB=/var/lib/statements/transaction_catalog.sqlite3`
в корневой `.env` и перезапустите службу. Не размещайте базу в публичной папке Nginx.
Сканирование на сервере сохраняет импортированные записи, если оригинальные файлы
есть только локально. Для новых отчётов перенесите обновлённую копию тем же способом.
