import base64
import json
import secrets
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .config import GitHubConfig
from .validation import detect_image_ext, sanitize_filename


class UploadError(Exception):
    """Ошибка загрузки в GitHub."""


@dataclass(frozen=True)
class UploadResult:
    url: str
    filename: str


class GitHubUploader:
    """Загрузка файлов через GitHub Contents API (PUT /repos/.../contents/...).
    Только stdlib urllib. GitHub-токен живёт исключительно на сервере."""

    API = "https://api.github.com"
    MAX_NAME_RETRIES = 5

    def __init__(self, cfg: GitHubConfig):
        self._cfg = cfg

    # ---------- низкоуровневый запрос ----------

    def _request(self, method: str, url: str, payload: dict | None = None) -> tuple[int, dict]:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": f"Bearer {self._cfg.token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "github-imagehost/1.0",
            "Content-Type": "application/json",
        })
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.status, json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as err:
            try:
                body = json.loads(err.read() or b"{}")
            except (json.JSONDecodeError, ValueError):
                body = {}
            return err.code, body
        except urllib.error.URLError as err:
            raise UploadError(f"GitHub недоступен: {err.reason}")

    # ---------- проверка при старте ----------

    def check(self) -> str | None:
        """None = всё хорошо, строка = текст предупреждения."""
        try:
            status, _ = self._request("GET", f"{self.API}/repos/{self._cfg.full_name}")
        except UploadError as err:
            return str(err)
        if status == 200:
            return None
        if status == 401:
            return ("GitHub отклонил токен (401). Токен недействителен или истёк — "
                    "выпустите новый PAT и обновите github.token в config.yml.")
        if status == 404:
            return (f"Репозиторий {self._cfg.full_name} не найден или у токена нет "
                    "доступа к нему (404). Проверьте github.repo и права PAT.")
        if status == 403:
            return "GitHub вернул 403: возможно, исчерпан rate limit или не хватает прав токена."
        return f"GitHub вернул неожиданный статус {status} при проверке репозитория."

    # ---------- загрузка ----------

    def _target_path(self, filename: str) -> str:
        return f"{self._cfg.folder}/{filename}" if self._cfg.folder else filename

    def _raw_url(self, path: str) -> str:
        c = self._cfg
        return f"https://raw.githubusercontent.com/{c.owner}/{c.repo}/refs/heads/{c.branch}/{path}"

    def upload(self, image_path: str, original_name: str) -> UploadResult:
        content = Path(image_path).read_bytes()

        # Повторная проверка содержимого на стороне загрузчика (defense in depth)
        ext = detect_image_ext(content[:16])
        if ext is None:
            raise UploadError("Файл не является изображением (JPEG/PNG/WebP/GIF) — загрузка отклонена")

        if self._cfg.filename_mode == "random":
            filename = secrets.token_hex(8) + ext
        else:
            filename = sanitize_filename(original_name, ext)

        encoded = base64.b64encode(content).decode("ascii")
        c = self._cfg

        for _ in range(self.MAX_NAME_RETRIES):
            path = self._target_path(filename)
            status, body = self._request(
                "PUT",
                f"{self.API}/repos/{c.owner}/{c.repo}/contents/{path}",
                {"message": f"upload {filename}", "content": encoded, "branch": c.branch},
            )
            if status in (200, 201):
                return UploadResult(url=self._raw_url(path), filename=filename)
            if status in (409, 422):
                # Файл с таким именем уже есть (нет sha в запросе) — берём новое имя
                stem = filename.rsplit(".", 1)[0]
                filename = f"{stem}-{secrets.token_hex(3)}{ext}"
                continue
            if status == 401:
                raise UploadError("GitHub отклонил токен (401) — обновите github.token в config.yml")
            if status == 404:
                raise UploadError("Репозиторий или ветка не найдены (404) — проверьте github.repo / github.branch")
            if status == 403:
                raise UploadError("GitHub вернул 403: rate limit или не хватает прав токена (нужно Contents: write)")
            raise UploadError(f"GitHub вернул {status}: {body.get('message', 'без описания')}")

        raise UploadError("Не удалось подобрать свободное имя файла за несколько попыток")
