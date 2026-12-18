"""Добавляем только отсутствующие пароли в локальный файл окружения."""

from pathlib import Path
import secrets

path = Path(__file__).with_name(".env.local")
values = {
    line.partition("=")[0] for line in path.read_text(encoding="utf-8-sig").splitlines()
}
with path.open("a", encoding="utf-8") as file:
    for service in "auth clients faq support products payments".split():
        key = service.upper() + "_DB_PASSWORD"
        if key not in values:
            file.write(f"\n{key}={secrets.token_hex(32)}\n")
