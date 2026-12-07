import hmac
import json
import mimetypes
import re
import tempfile
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .config import Config, UiAsset
from .jobs import QueueFullError, UploadQueue
from .security import AttackDetector, RateLimiter, SessionStore, TokenValidator
from .validation import ALLOWED_EXTENSIONS, detect_image_ext

COOKIE_NAME = "gh_session"


def _escape_attr(value: str) -> str:
    return (value.replace("&", "&amp;").replace('"', "&quot;")
            .replace("<", "&lt;").replace(">", "&gt;"))


def render_index(cfg: Config) -> bytes:
    """Подставляет ui.title / ui.icon / ui.favicon в шаблон index.html."""
    template = (cfg.server.web_dir / "index.html").read_text(encoding="utf-8")

    def asset_html(asset: UiAsset, css_class: str, alt: str) -> str:
        if asset.source == "none" or not asset.value:
            return ""
        src = asset.value if asset.source == "url" else asset.value.lstrip("/")
        return f'<img class="{css_class}" src="{_escape_attr(src)}" alt="{alt}">'

    favicon = cfg.ui.favicon
    if favicon.source == "none" or not favicon.value:
        favicon_link = ""
    else:
        href = favicon.value if favicon.source == "url" else favicon.value.lstrip("/")
        favicon_link = f'<link rel="icon" href="{_escape_attr(href)}">'

    html = (template
            .replace("{{app_title}}", _escape_attr(cfg.ui.title))
            .replace("{{brand_icon}}", asset_html(cfg.ui.icon, "brand-icon", "logo"))
            .replace("{{favicon_link}}", favicon_link))
    return html.encode("utf-8")


class ApiError(Exception):
    def __init__(self, status: int, message: str, **extra):
        super().__init__(message)
        self.status = status
        self.message = message
        self.extra = extra


def parse_multipart(body: bytes, content_type: str) -> tuple[dict, dict]:
    """Минимальный парсер multipart/form-data (замена удалённому cgi).
    Возвращает (fields, files): files[name] = (filename, bytes)."""
    match = re.search(r'boundary="?([^";]+)"?', content_type)
    if not match:
        raise ApiError(400, "Ожидается multipart/form-data с boundary")
    delimiter = b"--" + match.group(1).encode()
    fields, files = {}, {}
    for part in body.split(delimiter):
        if part.startswith(b"\r\n"):
            part = part[2:]
        if part.endswith(b"\r\n"):
            part = part[:-2]
        if not part or part == b"--":
            continue
        raw_headers, _, content = part.partition(b"\r\n\r\n")
        disposition = raw_headers.decode("utf-8", "replace")
        name_match = re.search(r'name="([^"]*)"', disposition)
        if not name_match:
            continue
        name = name_match.group(1)
        file_match = re.search(r'filename="([^"]*)"', disposition)
        if file_match and file_match.group(1):
            files[name] = (file_match.group(1), content)
        else:
            fields[name] = content.decode("utf-8", "replace")
    return fields, files


def make_handler(cfg: Config, jobs: UploadQueue, sessions: SessionStore,
                 validator: TokenValidator, limiter: RateLimiter):
    max_body = cfg.security.max_upload_mb * 1024 * 1024
    prefix = cfg.server.endpoint if cfg.server.endpoint != "/" else ""

    class Handler(BaseHTTPRequestHandler):
        server_version = "GHImageHost/1.0"

        def log_message(self, fmt, *args):
            # не логируем тела/токены, только строку запроса
            print(f"[{self.client_address[0]}] {fmt % args}")

        # ---------- низкоуровневые помощники ----------

        def _send(self, status: int, payload: bytes, content_type: str,
                  set_cookie: str | None = None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            # Внешние картинки разрешены для ui.icon / ui.favicon (source: url).
            # Скрипты и стили — по-прежнему только свои.
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; script-src 'self'; style-src 'self'; "
                             "img-src 'self' data: https:; connect-src 'self'; frame-ancestors 'none'; "
                             "base-uri 'none'; form-action 'self'")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            if set_cookie:
                self.send_header("Set-Cookie", set_cookie)
            self.end_headers()
            self.wfile.write(payload)

        def _json(self, status: int, obj: dict, set_cookie: str | None = None):
            self._send(status, json.dumps(obj).encode("utf-8"),
                       "application/json; charset=utf-8", set_cookie)

        def _read_body(self) -> bytes:
            length = int(self.headers.get("Content-Length", 0) or 0)
            if length > max_body:
                self.close_connection = True
                raise ApiError(413, f"Тело запроса больше {cfg.security.max_upload_mb} МБ")
            return self.rfile.read(length) if length else b""

        def _relative_path(self) -> str | None:
            path = urlparse(self.path).path
            if prefix and not (path == prefix or path.startswith(prefix + "/")):
                return None
            rel = path[len(prefix):] or "/"
            return rel if rel.startswith("/") else "/" + rel

        # ---------- авторизация ----------

        def _require_auth(self) -> None:
            auth_header = self.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                if validator.check(auth_header[7:]):
                    return
                raise ApiError(401, "Неверный токен доступа")
            cookie = SimpleCookie(self.headers.get("Cookie", ""))
            sid = cookie[COOKIE_NAME].value if COOKIE_NAME in cookie else ""
            session = sessions.get(sid) if sid else None
            if session is None:
                raise ApiError(401, "Сессия не найдена или истекла — введите токен")
            if not hmac.compare_digest(self.headers.get("X-CSRF-Token", ""), session["csrf"]):
                raise ApiError(403, "CSRF-токен отсутствует или неверен")

        def _easter_egg(self, where: str) -> ApiError:
            print(f"[!] Попытка инъекции ({where}) с IP {self.client_address[0]}")
            return ApiError(418, "Never gonna give you up… 🎵", easter_egg=True)

        # ---------- маршрутизация ----------

        def do_GET(self):
            try:
                self._route_get()
            except ApiError as err:
                self._json(err.status, {"error": err.message, **err.extra})
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_POST(self):
            try:
                self._route_post()
            except ApiError as err:
                self._json(err.status, {"error": err.message, **err.extra})
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _route_get(self):
            rel = self._relative_path()
            if rel is None:
                raise ApiError(404, "Not found")

            if rel == "/api/meta":
                return self._json(200, {
                    "max_upload_mb": cfg.security.max_upload_mb,
                    "allowed_extensions": list(ALLOWED_EXTENSIONS),
                    "title": cfg.ui.title,
                })

            if rel == "/api/session":
                cookie = SimpleCookie(self.headers.get("Cookie", ""))
                sid = cookie[COOKIE_NAME].value if COOKIE_NAME in cookie else ""
                session = sessions.get(sid) if sid else None
                if session is None:
                    return self._json(200, {"authenticated": False})
                return self._json(200, {"authenticated": True, "csrf_token": session["csrf"]})

            if rel.startswith("/api/jobs/"):
                self._require_auth()
                job = jobs.get(rel[len("/api/jobs/"):])
                if job is None:
                    raise ApiError(404, "Задача не найдена")
                return self._json(200, job)

            # index.html рендерится с подстановкой ui-параметров
            if rel == "/":
                return self._send(200, render_index(cfg), "text/html; charset=utf-8")

            # статика веб-интерфейса
            filename = rel.lstrip("/")
            file_path = (cfg.server.web_dir / filename).resolve()
            if not file_path.is_relative_to(cfg.server.web_dir) or not file_path.is_file():
                raise ApiError(404, "Not found")   # path traversal закрыт
            content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
            self._send(200, file_path.read_bytes(), content_type)

        def _route_post(self):
            rel = self._relative_path()
            if rel is None:
                raise ApiError(404, "Not found")
            if rel == "/api/auth":
                return self._handle_auth()
            if rel == "/api/logout":
                return self._handle_logout()
            if rel == "/api/upload":
                return self._handle_upload()
            raise ApiError(404, "Not found")

        # ---------- обработчики API ----------

        def _handle_auth(self):
            ip = self.client_address[0]
            if not limiter.allow(ip):
                raise ApiError(429, "Слишком много попыток, подождите минуту")
            try:
                data = json.loads(self._read_body() or b"{}")
            except json.JSONDecodeError:
                raise ApiError(400, "Некорректный JSON")
            token = data.get("token", "")
            remember = bool(data.get("remember", False))

            if AttackDetector.is_attack(token):
                raise self._easter_egg("auth token")
            if not validator.check(token):
                raise ApiError(401, "Неверный токен доступа")

            sid, session = sessions.create(remember=remember)
            cookie = f"{COOKIE_NAME}={sid}; HttpOnly; SameSite=Strict; Path={prefix or '/'}"
            if cfg.server.secure_cookies:
                cookie += "; Secure"
            if remember:
                cookie += f"; Max-Age={int(session['expires_at'] - time.time())}"
            self._json(200, {"csrf_token": session["csrf"],
                             "expires_at": session["expires_at"], "remember": remember},
                       set_cookie=cookie)

        def _handle_logout(self):
            cookie = SimpleCookie(self.headers.get("Cookie", ""))
            if COOKIE_NAME in cookie:
                sessions.revoke(cookie[COOKIE_NAME].value)
            self._json(200, {"ok": True},
                       set_cookie=f"{COOKIE_NAME}=; HttpOnly; SameSite=Strict; "
                                  f"Path={prefix or '/'}; Max-Age=0")

        def _handle_upload(self):
            self._require_auth()  # серверная проверка на КАЖДЫЙ запрос
            content_type = self.headers.get("Content-Type", "")
            if "multipart/form-data" not in content_type:
                raise ApiError(400, "Ожидается multipart/form-data")
            fields, files = parse_multipart(self._read_body(), content_type)

            filename, content = files.get("image", ("", b""))

            if AttackDetector.is_attack(filename, *fields.values()):
                raise self._easter_egg("upload fields")
            if not content:
                raise ApiError(400, "Передайте файл в поле 'image'")

            # СТРОГАЯ проверка: только картинки и гифки, по магическим байтам.
            # Расширение и MIME клиента игнорируются. Всё остальное — отказ.
            ext = detect_image_ext(content[:16])
            if ext is None:
                raise ApiError(415, "Недопустимый тип файла. Принимаются только "
                                    "изображения: JPEG, PNG, WebP и GIF "
                                    "(включая анимированные). Загрузка отклонена.")

            # имя файла клиента нигде не используется как путь — случайное имя в tempdir
            tmp = tempfile.NamedTemporaryFile(suffix=ext, delete=False)
            tmp.write(content)
            tmp.close()
            try:
                job_id = jobs.submit(tmp.name, filename)
            except QueueFullError as err:
                Path(tmp.name).unlink(missing_ok=True)
                raise ApiError(503, str(err))
            self._json(202, {"job_id": job_id, "status": "queued"})

    return Handler


def run_server(cfg: Config, jobs: UploadQueue, sessions: SessionStore,
               validator: TokenValidator, limiter: RateLimiter) -> None:
    handler = make_handler(cfg, jobs, sessions, validator, limiter)
    server = ThreadingHTTPServer((cfg.server.host, cfg.server.port), handler)
    base = cfg.server.endpoint.rstrip("/")
    print(f"Веб-интерфейс: http://{cfg.server.host}:{cfg.server.port}{base}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nОстанавливаемся…")
        server.shutdown()
