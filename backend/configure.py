
import argparse
from getpass import getpass
import os
from pathlib import Path
import re
from secrets import token_urlsafe
from tempfile import NamedTemporaryFile
from urllib.parse import unquote, urlsplit

from app.passwords import FORMAT, hash_password

ROOT = Path(__file__).resolve().parents[1]


def new_password():
    first = getpass("Новый пароль администратора (от 12 символов): ")
    if len(first) < 12 or not first.strip():
        raise SystemExit("Пароль слишком короткий. Настройки не изменены.")
    if first != getpass("Повторите пароль: "):
        raise SystemExit("Пароли не совпадают. Настройки не изменены.")
    return first


def configure(root, reset=False):
    target = root / ".env"
    exists = target.is_file()
    source = target if exists else root / ".env.example"
    lines = source.read_text(encoding="utf-8-sig").splitlines()
    values = {}
    keep = []
    for line in lines:
        match = re.match(r"^\s*(?:export\s+)?(\w+)\s*=\s*(.*)$", line)
        if not match:
            keep.append(line)
            continue
        key, raw = match.groups()
        raw = raw.strip()
        if raw.startswith(("'", '"')):
            if not raw.endswith(raw[0]) or len(raw) < 2:
                raise SystemExit(f"Проверьте кавычки в {key}. Файл не изменён.")
            value = raw[1:-1]
        else:
            value = re.split(r"\s+#", raw, 1)[0].strip()
        values[key] = value
        if key not in {
            "ADMIN_PASSWORD",
            "ADMIN_PASSWORD_HASH",
            "JWT_SECRET",
            "BACKEND_PASSWORD",
            "POSTGRES_PASSWORD",
        }:
            keep.append(line)
    pg = values.get("POSTGRES_PASSWORD")
    backend = values.get("BACKEND_PASSWORD")
    if not exists:
        pg, backend = token_urlsafe(36), token_urlsafe(36)
    if not backend and values.get("DATABASE_URL"):
        db = urlsplit(values["DATABASE_URL"])
        if db.username == "furniture_backend":
            backend = unquote(db.password or "")
    if not pg or not backend:
        raise SystemExit(
            "Укажите фактические POSTGRES_PASSWORD и BACKEND_PASSWORD в .env."
        )
    old = values.get("ADMIN_PASSWORD")
    encoded = values.get("ADMIN_PASSWORD_HASH", "")
    if reset or (not old and not encoded):
        encoded = hash_password(new_password())
    elif not encoded and old:
        encoded = hash_password(old)
    if not FORMAT.fullmatch(encoded):
        raise SystemExit("Некорректный хеш. Запустите configure.py --reset-admin.")
    secret = values.get("JWT_SECRET", "")
    if reset or old or len(secret) < 32:
        secret = token_urlsafe(48)
    for k, v in (
        ("POSTGRES_PASSWORD", pg),
        ("BACKEND_PASSWORD", backend),
        ("JWT_SECRET", secret),
    ):
        if any(c in v for c in ("'", "\n", "\r", "\\")):
            raise SystemExit(
                f"Для {k} требуется ручная настройка экранирования. Файл не изменён."
            )
        keep.append(f"{k}='{v}'")
    keep.append("ADMIN_PASSWORD_HASH=" + encoded)
    content = "\n".join(keep) + "\n"
    if exists and target.read_text(encoding="utf-8") == content:
        print("Настройки актуальны.")
        return
    with NamedTemporaryFile(
        mode="w", dir=root, prefix=".env.", delete=False, encoding="utf-8"
    ) as output:
        output.write(content)
    try:
        os.replace(output.name, target)
    finally:
        Path(output.name).unlink(missing_ok=True)
    print("Настройки сохранены. Для входа используйте пароль администратора, а не хеш.")
    if old and not reset:
        print(
            "Пароль перенесён. Для его смены запустите python backend/configure.py --reset-admin."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--reset-admin", action="store_true", help="Сменить пароль и ключ JWT"
    )
    configure(ROOT, parser.parse_args().reset_admin)
