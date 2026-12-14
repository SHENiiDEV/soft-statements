# Ubuntu + Nginx: statements.soft-projects.io

Рабочий каталог: **`/var/www/statements.soft-projects.io`**.
Схема: **HTTPS → Nginx на Ubuntu → 127.0.0.1:5050 → Docker / Gunicorn**.
Caddy из `compose.https.yaml` в этой конфигурации не запускается.

## 1. Подготовка Ubuntu и DNS

Подойдёт Ubuntu 22.04/24.04 LTS или новее с Docker Engine и Docker Compose v2.
Проверьте `docker version` и `docker compose version`. Установка Docker описана
в [официальной инструкции для Ubuntu](https://docs.docker.com/engine/install/ubuntu/).
Все команды Docker ниже выполняются пользователем, имеющим доступ к Docker daemon.

Добавьте DNS-запись **A** для `statements.soft-projects.io`, направленную на IPv4 сервера.
Если есть запись **AAAA**, она должна вести на работающий IPv6 этого же сервера.
Снаружи должны быть доступны TCP-порты **80 и 443**.

```bash
sudo apt-get update
sudo apt-get install -y git nginx certbot
sudo systemctl enable --now nginx
```

## 2. Код и .env

Для нового пустого каталога:

```bash
sudo install -d -o "$(id -un)" -g "$(id -gn)" /var/www/statements.soft-projects.io
git clone https://github.com/SHENiiDEV/soft-statements.git /var/www/statements.soft-projects.io
cd /var/www/statements.soft-projects.io
cp deploy/nginx.env.example .env
chmod 600 .env
nano .env
```

Обязательно заполните:

```dotenv
DEMO_USER=your-login
DEMO_PASSWORD=your-long-password
SECRET_KEY=your-random-secret-at-least-32-characters
OPENAI_API_KEY=
```

Создать случайный секрет сессий:

```bash
python3 -c 'import secrets; print(secrets.token_hex(32))'
```

В образце уже выставлены `COOKIE_SECURE=1`, `TRUST_PROXY=1`, `HOST_PORT=5050`
и `DOMAIN=statements.soft-projects.io`. Сохраните один и тот же `SECRET_KEY` при
обновлениях: он нужен для действующих сессий. Ключ OpenAI необязателен;
без него работает локальный генератор. Файл `.env` остаётся только на сервере.

## 3. Приложение

```bash
cd /var/www/statements.soft-projects.io
mkdir -p private-samples
docker compose -f compose.yaml -f compose.nginx.yaml up -d --build --wait --wait-timeout 240
curl --fail http://127.0.0.1:5050/healthz
```

Ожидаемый ответ: `{"status":"ok"}`. Контейнер публикует порт только на loopback;
внешние посетители будут входить через Nginx. У Docker уже включён `restart: unless-stopped`.
В приложении используются два синхронных процесса Gunicorn и общая SQLite-база в volume.

Если запуск не удался:

```bash
docker compose -f compose.yaml -f compose.nginx.yaml logs --tail=100 web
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
docker compose -f compose.yaml -f compose.nginx.yaml up -d --build --wait --wait-timeout 240
curl --fail http://127.0.0.1:5050/healthz
```

Если в обновлении изменены файлы Nginx, повторите команды установки из шага 6.
После изменения пароля или ключа OpenAI в `.env` выполните:

```bash
docker compose -f compose.yaml -f compose.nginx.yaml up -d --force-recreate --wait --wait-timeout 240 web
```

SQLite и сохранённые документы остаются в volume при пересоздании контейнера.
Команда `docker compose down -v` удаляет этот volume, поэтому для обычных обновлений
используйте `up -d --build`.

## 9. Резервная копия и приватные примеры

```bash
cd /var/www/statements.soft-projects.io
mkdir -p -m 700 .backups
docker compose -f compose.yaml -f compose.nginx.yaml exec -T web python -c "import sqlite3; src=sqlite3.connect('/data/statements.sqlite3'); dst=sqlite3.connect('/data/backup.sqlite3'); src.backup(dst); dst.close(); src.close()"
docker compose -f compose.yaml -f compose.nginx.yaml cp web:/data/backup.sqlite3 ".backups/statements-$(date -u +%Y%m%dT%H%M%SZ).sqlite3"
```

Приватные JSON/PDF-примеры переносите отдельно в `private-samples/<bank-id>/`.
`.env`, `.backups` и личные выписки исключены из Git и Docker-образа.
Примеры в репозитории синтетические.

Документация: [Nginx proxy](https://nginx.org/en/docs/http/ngx_http_proxy_module.html),
[Certbot webroot и обновление](https://eff-certbot.readthedocs.io/en/stable/using.html#webroot).
