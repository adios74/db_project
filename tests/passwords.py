
from pathlib import Path
from secrets import token_urlsafe
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from configure import configure
from app.passwords import hash_password, verify_password


def run():
    password = "Проверка " + token_urlsafe(20)
    a, b = hash_password(password), hash_password(password)
    assert a != b and verify_password(password, a) and verify_password(password, b)
    assert not verify_password(password + "!", a)
    assert not verify_password(password, "invalid")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        target = root / ".env"
        (root / ".env.example").write_text(
            (Path(__file__).resolve().parents[1] / ".env.example").read_text()
        )
        with patch("configure.new_password", return_value=password):
            configure(root)
        assert password not in target.read_text()
        pg, backend = token_urlsafe(15), token_urlsafe(17)
        target.write_text(
            f"POSTGRES_PASSWORD={pg}\nBACKEND_PASSWORD={backend}\nADMIN_PASSWORD={password}\n",
            encoding="utf-8",
        )
        configure(root)
        migrated = target.read_text(encoding="utf-8")
        assert "ADMIN_PASSWORD=" not in migrated and password not in migrated
        assert pg in migrated and backend in migrated
        encoded = migrated.split("ADMIN_PASSWORD_HASH=")[1].strip()
        assert verify_password(password, encoded)
        configure(root)
        assert target.read_text(encoding="utf-8") == migrated
        with patch("configure.new_password", return_value=token_urlsafe(20)):
            configure(root, reset=True)
        changed = target.read_text(encoding="utf-8")
        assert encoded not in changed
        assert (
            changed.split("JWT_SECRET=")[1].splitlines()[0]
            != migrated.split("JWT_SECRET=")[1].splitlines()[0]
        )
        print("Проверены соль, пароль, миграция, повтор настройки и смена ключа JWT.")


if __name__ == "__main__":
    run()
