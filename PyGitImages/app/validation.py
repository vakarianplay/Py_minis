import re

# Единственный источник правды о допустимых типах файлов.
# Проверка ТОЛЬКО по магическим байтам содержимого:
# расширение и MIME от клиента игнорируются полностью.
ALLOWED_EXTENSIONS = (".jpg", ".png", ".webp", ".gif")


def detect_image_ext(head: bytes) -> str | None:
    """Определяет тип изображения по сигнатуре. None = не картинка."""
    if head.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    if head[:6] in (b"GIF87a", b"GIF89a"):   # GIF89a покрывает анимированные GIF
        return ".gif"
    return None


def sanitize_filename(name: str, ext: str) -> str:
    """Безопасное имя файла для git-пути: без слэшей, '..', спецсимволов.
    Расширение всегда берётся из проверенного содержимого, не от клиента."""
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    stem = name.rsplit(".", 1)[0] if "." in name else name
    stem = re.sub(r"[^A-Za-z0-9._-]", "_", stem)
    stem = stem.strip("._")[:64] or "image"
    return stem + ext
