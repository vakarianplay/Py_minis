#!/usr/bin/env python3
# config_wizard.py
# Multilingual (ru/en) step-by-step config setup wizard.

import hashlib
import json
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

LANGUAGES = {
    "ru": {
        "welcome": "=== Мастер настройки конфига ===",
        "hint": "Оставьте поле пустым, чтобы использовать значение по умолчанию.",
        "config_path": "Путь к файлу конфигурации",
        "required_suffix": " (обязательно)",
        "required_error": "Значение обязательно. Попробуйте ещё раз.",
        "invalid_integer": "Введите целое число.",
        "min_value_error": "Значение должно быть не меньше {min}.",
        "invalid_choice": "Неверный выбор.",
        "choice_prompt": "Выберите 1-{n}",
        "default": "(по умолчанию)",
        "warning_0000": "Предупреждение: 0.0.0.0 небезопасен без HTTPS-прокси.",
        "warning_repo_format": "Предупреждение: формат репозитория должен быть владелец/репозиторий.",
        "section_server": "--- Сервер ---",
        "server_host": "Host",
        "server_port": "Port",
        "server_endpoint": "Endpoint (базовый путь веб-интерфейса)",
        "server_web_dir": "web_dir",
        "server_secure_cookies": "Secure cookies (true за HTTPS)",
        "section_security": "--- Безопасность ---",
        "security_access_token": "Access token (plain text, будет захеширован SHA-256)",
        "security_hash_shown": "Хэш SHA-256: {hash}",
        "security_token_empty_warning": "Предупреждение: токен доступа не задан.",
        "security_session_ttl": "Session TTL (hours)",
        "security_remember_ttl": "Remember TTL (days)",
        "security_sessions_file": "Sessions file",
        "security_max_upload_mb": "Max upload (MB)",
        "security_auth_attempts": "Auth attempts per minute",
        "security_max_pending_jobs": "Max pending jobs",
        "section_github": "--- GitHub ---",
        "github_token": "GitHub Personal Access Token (fine-grained PAT)",
        "github_repo": "Репозиторий (владелец/репозиторий)",
        "github_branch": "Branch",
        "github_folder": "Папка в репозитории (пусто = корень)",
        "github_filename_mode": "Режим имени файла",
        "section_ui": "--- Интерфейс ---",
        "ui_title": "Заголовок страницы",
        "ui_asset_source": "{label} — источник",
        "ui_asset_value": "{label} — значение",
        "ui_icon": "Иконка",
        "ui_favicon": "Favicon",
        "summary_header": "=== Итоговый конфиг ===",
        "save_prompt": "Сохранить конфиг?",
        "save_cancelled": "Сохранение отменено.",
        "saved": "Конфиг сохранён в {path}",
        "done": "Готово. Запустите приложение с этим конфигом.",
        "interrupted": "Прервано пользователем.",
    },
    "en": {
        "welcome": "=== Config Setup Wizard ===",
        "hint": "Leave field blank to use default value.",
        "config_path": "Config file path",
        "required_suffix": " (required)",
        "required_error": "Value is required. Try again.",
        "invalid_integer": "Enter an integer.",
        "min_value_error": "Value must be at least {min}.",
        "invalid_choice": "Invalid choice.",
        "choice_prompt": "Choose 1-{n}",
        "default": "(default)",
        "warning_0000": "Warning: 0.0.0.0 is unsafe without HTTPS proxy.",
        "warning_repo_format": "Warning: repository format should be owner/repo.",
        "section_server": "--- Server ---",
        "server_host": "Host",
        "server_port": "Port",
        "server_endpoint": "Endpoint (base path for web interface)",
        "server_web_dir": "web_dir",
        "server_secure_cookies": "Secure cookies (true behind HTTPS)",
        "section_security": "--- Security ---",
        "security_access_token": "Access token (plain text, will be SHA-256 hashed)",
        "security_hash_shown": "SHA-256 hash: {hash}",
        "security_token_empty_warning": "Warning: access token not set.",
        "security_session_ttl": "Session TTL (hours)",
        "security_remember_ttl": "Remember TTL (days)",
        "security_sessions_file": "Sessions file",
        "security_max_upload_mb": "Max upload (MB)",
        "security_auth_attempts": "Auth attempts per minute",
        "security_max_pending_jobs": "Max pending jobs",
        "section_github": "--- GitHub ---",
        "github_token": "GitHub Personal Access Token (fine-grained PAT)",
        "github_repo": "Repository (owner/repo)",
        "github_branch": "Branch",
        "github_folder": "Folder in repository (empty = root)",
        "github_filename_mode": "Filename mode",
        "section_ui": "--- UI ---",
        "ui_title": "Page title",
        "ui_asset_source": "{label} — source",
        "ui_asset_value": "{label} — value",
        "ui_icon": "Icon",
        "ui_favicon": "Favicon",
        "summary_header": "=== Final config ===",
        "save_prompt": "Save config?",
        "save_cancelled": "Save cancelled.",
        "saved": "Config saved to {path}",
        "done": "Done. Run the application with this config.",
        "interrupted": "Interrupted by user.",
    },
}

DEFAULT_PATH = "config.yml"


def tr(lang, key, **kwargs):
    return LANGUAGES[lang][key].format(**kwargs)


def choose_language():
    print("1. Russian / Русский")
    print("2. English")
    while True:
        raw = input("Select language: ").strip()
        if raw == "1":
            return "ru"
        if raw == "2":
            return "en"
        print("Invalid choice.")


def ask(tr, prompt, default=None, required=False):
    suffix = f" [{default}]" if default is not None else ""
    if required:
        suffix = tr("required_suffix") + suffix
    while True:
        value = input(f"{prompt}{suffix}: ").strip()
        if not value:
            if default is not None:
                return default
            if not required:
                return ""
            print(tr("required_error"))
            continue
        return value


def ask_bool(tr, prompt, default=False):
    default_str = "Y/n" if default else "y/N"
    while True:
        value = input(f"{prompt} [{default_str}]: ").strip().lower()
        if not value:
            return default
        if value in ("y", "yes", "д", "да"):
            return True
        if value in ("n", "no", "н", "нет"):
            return False
        print(tr("invalid_choice"))


def ask_int(tr, prompt, default=None, min_value=1):
    while True:
        raw = ask(tr, prompt, default=str(default) if default is not None else None)
        if raw == "" and default is not None:
            return default
        try:
            value = int(raw)
        except ValueError:
            print(tr("invalid_integer"))
            continue
        if value < min_value:
            print(tr("min_value_error", min=min_value))
            continue
        return value


def ask_choice(tr, prompt, choices, default=None):
    print(f"{prompt}")
    for i, choice in enumerate(choices, 1):
        marker = f" {tr('default')}" if choice == default else ""
        print(f"  {i}. {choice}{marker}")
    while True:
        raw = input(f"{tr('choice_prompt', n=len(choices))}: ").strip()
        if not raw and default is not None:
            return default
        if raw.isdigit():
            idx = int(raw)
            if 1 <= idx <= len(choices):
                return choices[idx - 1]
        print(tr("invalid_choice"))


def validate_host(tr, host):
    if host == "0.0.0.0":
        print(tr("warning_0000"))
    return host


def validate_endpoint(endpoint):
    if not endpoint.startswith("/"):
        endpoint = "/" + endpoint
    return endpoint


def validate_repo(tr, repo):
    if "/" not in repo:
        print(tr("warning_repo_format"))
    return repo


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_config(tr, path, data):
    if yaml is not None:
        with open(path, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)
    else:
        with open(path, "w", encoding="utf-8") as f:
            _dump_manual(f, data)
    print(tr("saved", path=path))


def _dump_manual(f, data, indent=0):
    for key, value in data.items():
        prefix = "  " * indent
        if isinstance(value, dict):
            f.write(f"{prefix}{key}:\n")
            _dump_manual(f, value, indent + 1)
        else:
            f.write(f"{prefix}{key}: {value}\n")


def main():
    lang = choose_language()
    t = lambda key, **kwargs: LANGUAGES[lang][key].format(**kwargs)

    print(t("welcome"))
    print(t("hint"))
    print()

    config_path = ask(t, t("config_path"), default=DEFAULT_PATH)

    config = {}

    # --- server ---
    print(t("section_server"))
    server = {}
    server["host"] = validate_host(t, ask(t, t("server_host"), default="127.0.0.1"))
    server["port"] = ask_int(t, t("server_port"), default=8080)
    server["endpoint"] = validate_endpoint(ask(t, t("server_endpoint"), default="/uploader"))
    server["web_dir"] = ask(t, t("server_web_dir"), default="./web")
    server["secure_cookies"] = ask_bool(t, t("server_secure_cookies"), default=False)
    config["server"] = server

    # --- security ---
    print(t("section_security"))
    security = {}
    raw_token = ask(t, t("security_access_token"), required=False)
    if raw_token:
        security["access_token_sha256"] = sha256(raw_token)
        print(t("security_hash_shown", hash=security["access_token_sha256"]))
    else:
        security["access_token_sha256"] = ""
        print(t("security_token_empty_warning"))
    security["session_ttl_hours"] = ask_int(t, t("security_session_ttl"), default=12)
    security["remember_ttl_days"] = ask_int(t, t("security_remember_ttl"), default=30)
    security["sessions_file"] = ask(t, t("security_sessions_file"), default="./data/sessions.json")
    security["max_upload_mb"] = ask_int(t, t("security_max_upload_mb"), default=10)
    security["auth_attempts_per_minute"] = ask_int(t, t("security_auth_attempts"), default=5)
    security["max_pending_jobs"] = ask_int(t, t("security_max_pending_jobs"), default=20)
    config["security"] = security

    # --- github ---
    print(t("section_github"))
    github = {}
    github["token"] = ask(t, t("github_token"))
    github["repo"] = validate_repo(t, ask(t, t("github_repo")))
    github["branch"] = ask(t, t("github_branch"), default="main")
    github["folder"] = ask(t, t("github_folder"), default="")
    github["filename_mode"] = ask_choice(t, t("github_filename_mode"), ["original", "random"], default="original")
    config["github"] = github

    # --- ui ---
    print(t("section_ui"))
    ui = {}
    ui["title"] = ask(t, t("ui_title"), default='Best photo hosting')

    def ask_asset(label):
        source = ask_choice(t, t("ui_asset_source", label=label), ["url", "file", "none"], default="url")
        if source == "none":
            return {"source": "none", "value": ""}
        value = ask(t, t("ui_asset_value", label=label), required=True)
        return {"source": source, "value": value}

    ui["icon"] = ask_asset(t("ui_icon"))
    ui["favicon"] = ask_asset(t("ui_favicon"))
    config["ui"] = ui

    # --- summary ---
    print("\n" + t("summary_header"))
    if yaml is not None:
        print(yaml.safe_dump(config, allow_unicode=True, sort_keys=False))
    else:
        print(json.dumps(config, ensure_ascii=False, indent=2))

    if not ask_bool(t, t("save_prompt"), default=True):
        print(t("save_cancelled"))
        return

    write_config(t, config_path, config)
    print(t("done"))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n" + LANGUAGES["ru"]["interrupted"])
        sys.exit(1)