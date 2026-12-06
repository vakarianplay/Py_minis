# GitHub Image Host

Хостинг картинок в GitHub-репозитории с выдачей прямых raw-ссылок вида
`https://raw.githubusercontent.com/OWNER/REPO/refs/heads/main/file.jpg`.

Зависимости: только `pyyaml`. HTTP-сервер — Python stdlib, GitHub API — urllib.
Принимаются ТОЛЬКО изображения JPEG / PNG / WebP / GIF (проверка по магическим
байтам содержимого, расширение и MIME клиента игнорируются).

## Запуск

```
python -m pip install -r requirements.txt
python main.py --hash-token        # хэш токена доступа -> config.yml
# создайте GitHub PAT (Contents: Read and write на ваш репозиторий)
# и впишите его в github.token, репозиторий — в github.repo
python main.py --check             # проверить доступ к репозиторию
python main.py                     # сервер + веб-интерфейс
```

## API (curl)

```
curl -X POST http://127.0.0.1:8080/api/upload ^
  -H "Authorization: Bearer ВАШ_ТОКЕН" -F "image=@photo.jpg"
# -> 202 {"job_id": "...", "status": "queued"}

curl http://127.0.0.1:8080/api/jobs/JOB_ID -H "Authorization: Bearer ВАШ_ТОКЕН"
# -> {"status": "done", "url": "https://raw.githubusercontent.com/...", ...}
```

## Безопасность

- Токен доступа к интерфейсу хранится в конфиге только как SHA-256-хэш.
- GitHub PAT живёт только на сервере и никогда не отдаётся клиентам.
- Персистентные сессии (JSON, атомарная запись), HttpOnly + SameSite=Strict
  cookie, CSRF-токен, rate-limit авторизации, строгий CSP, вывод только
  через textContent, имена файлов санитизируются.
- Пасхалка: при SQLi/XSS-паттернах форма заменяется на rickroll-гифку
  (детектор и на клиенте, и на сервере; это развлечение, не защита).
