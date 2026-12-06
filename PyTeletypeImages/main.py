import re
from playwright.sync_api import sync_playwright

# Настройки
POST_URL = "https://teletype.in"  # Ссылка на нужный пост
IMAGE_PATH = "photo.jpg"                             # Путь к локальной картинке
SESSION_DIR = "./teletype_session"                   # Папка с сохраненной сессией

def upload_image_in_comment(post_url: str, image_path: str) -> str:
    with sync_playwright() as p:
        # Используем сохраненную сессию Telegram
        context = p.chromium.launch_persistent_context(
            user_data_dir=SESSION_DIR,
            headless=True  # Поставьте False, если нужно визуально отладить селекторы
        )
        page = context.new_page()
        page.goto(post_url, wait_until="networkidle")

        # Прокручиваем страницу вниз, чтобы подгрузился блок комментариев
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(1500)

        # Находим input[type="file"] внутри блока комментариев
        # (На странице поста обычно только один input для файлов — в форме комментария)
        file_input = page.locator("input[type='file']").last

        # Перехватываем сетевой ответ от API загрузки файлов Teletype
        with page.expect_response(
            lambda res: res.status in (200, 201) and ("upload" in res.url or "media" in res.url or "file" in res.url),
            timeout=30000
        ) as response_info:
            file_input.set_input_files(image_path)

        # Извлекаем прямую ссылку на изображение из JSON-ответа сервера
        response_data = response_info.value.json()
        direct_url = _extract_url(response_data)

        # Ждем небольшую паузу, чтобы превью закрепилось в форме, и отправляем комментарий
        page.wait_for_timeout(1000)
        submit_btn = page.locator(
            "button[type='submit'], button:has-text('Отправить'), button:has-text('Send')"
        ).last
        submit_btn.click()

        # Ждем завершения отправки комментария
        page.wait_for_timeout(2000)
        context.close()
        return direct_url

def _extract_url(data) -> str:
    """Рекурсивно ищет URL картинки в ответе API загрузки."""
    if isinstance(data, str) and data.startswith("http") and re.search(r"\.(jpg|jpeg|png|webp|gif)", data, re.I):
        return data
    if isinstance(data, dict):
        for val in data.values():
            found = _extract_url(val)
            if found:
                return found
    if isinstance(data, list):
        for item in data:
            found = _extract_url(item)
            if found:
                return found
    return ""

if __name__ == "__main__":
    url = upload_image_in_comment(POST_URL, IMAGE_PATH)
    print("Прямая ссылка на файл:", url)
