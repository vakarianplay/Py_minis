import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path


class TokenValidator:
    """SHA-256 введённого токена против хэша из конфига, константное время."""

    def __init__(self, expected_sha256: str):
        self._expected = expected_sha256.lower()

    def check(self, token: str) -> bool:
        if not isinstance(token, str) or not token or len(token) > 512:
            return False
        digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        return hmac.compare_digest(digest, self._expected)


class SessionStore:
    """Персистентные сессии: JSON-файл с атомарной записью и правами 600.
    Переживают перезапуск сервера. Никакого SQL."""

    def __init__(self, path: Path, ttl_hours: int, remember_days: int):
        self._path = path
        self._ttl = ttl_hours * 3600
        self._remember_ttl = remember_days * 86400
        self._lock = threading.Lock()
        self._sessions: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        if self._path.exists():
            try:
                self._sessions = json.loads(self._path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                self._sessions = {}
        self._purge()
        self._save()

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._sessions), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)   # на Windows no-op, на POSIX — только владелец
        except OSError:
            pass
        os.replace(tmp, self._path)

    def _purge(self) -> None:
        now = time.time()
        self._sessions = {s: v for s, v in self._sessions.items() if v["expires_at"] > now}

    def create(self, remember: bool) -> tuple[str, dict]:
        sid = secrets.token_urlsafe(32)
        ttl = self._remember_ttl if remember else self._ttl
        session = {
            "csrf": secrets.token_urlsafe(32),
            "expires_at": time.time() + ttl,
            "remember": remember,
        }
        with self._lock:
            self._purge()
            self._sessions[sid] = session
            self._save()
        return sid, session

    def get(self, sid: str) -> dict | None:
        with self._lock:
            session = self._sessions.get(sid)
            if session and session["expires_at"] < time.time():
                del self._sessions[sid]
                self._save()
                return None
            return session

    def revoke(self, sid: str) -> None:
        with self._lock:
            if self._sessions.pop(sid, None) is not None:
                self._save()


class RateLimiter:
    """Скользящее окно: N попыток авторизации в минуту на IP."""

    def __init__(self, max_attempts: int, window_sec: int = 60):
        self._max = max_attempts
        self._window = window_sec
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.time()
        with self._lock:
            hits = [t for t in self._hits.get(key, []) if now - t < self._window]
            if len(hits) >= self._max:
                self._hits[key] = hits
                return False
            hits.append(now)
            self._hits[key] = hits
            return True


class AttackDetector:
    """Эвристики SQLi/XSS. НЕ основная защита (её обеспечивают отсутствие
    SQL, whitelist-валидация и экранирование) — триггер пасхалки и лог."""

    _SQLI = re.compile(
        r"(\bunion\b[\s\S]{0,40}\bselect\b|\bselect\b[\s\S]{0,40}\bfrom\b"
        r"|\binsert\s+into\b|\bdrop\s+table\b|\bdelete\s+from\b|\bupdate\b\s+\w+\s+\bset\b"
        r"|\b(or|and)\b\s*['\"]?\d+['\"]?\s*=\s*['\"]?\d+"
        r"|'\s*(or|and)\s*'|--\s|;\s*(drop|delete|insert|update)\b"
        r"|\bsleep\s*\(|\bbenchmark\s*\(|information_schema|\bxp_cmdshell\b)",
        re.I,
    )
    _XSS = re.compile(
        r"(<\s*(script|iframe|svg|object|embed|img)\b|javascript\s*:"
        r"|\bon(error|load|click|mouseover|focus|animationstart)\s*="
        r"|alert\s*\(|document\.cookie|\beval\s*\(|expression\s*\()",
        re.I,
    )

    @classmethod
    def is_attack(cls, *values: str) -> bool:
        for value in values:
            if isinstance(value, str) and (cls._SQLI.search(value) or cls._XSS.search(value)):
                return True
        return False
