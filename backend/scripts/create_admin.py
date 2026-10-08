"""Creates the first administrator and organization.

Usage (inside the api container):
    python -m scripts.create_admin
    python -m scripts.create_admin --email ana@empresa.com --name Ana --org "Mi equipo"

The password is read from CRONOBIT_ADMIN_PASSWORD or asked interactively.
"""

import argparse
import asyncio
import getpass
import os
import sys

from pydantic import ValidationError

from app.core.config import get_settings
from app.core.errors import Conflict
from app.db.session import Database
from app.schemas.auth import BootstrapIn
from app.services import auth as auth_service


def ask(label: str, current: str | None) -> str:
    return current or input(f"{label}: ").strip()


def ask_password() -> str:
    if password := os.environ.get("CRONOBIT_ADMIN_PASSWORD"):
        return password
    while True:
        password = getpass.getpass("Contraseña (mínimo 8 caracteres): ")
        if password == getpass.getpass("Repite la contraseña: "):
            return password
        print("Las contraseñas no coinciden. Intenta de nuevo.")


async def create_admin(data: BootstrapIn) -> int:
    settings = get_settings()
    database = Database(settings.database_url)
    try:
        async with database.sessionmaker() as session:
            await auth_service.bootstrap(session, settings, data)
    except Conflict:
        print("Ya existe al menos un usuario en el servidor; no se creó otro administrador.")
        return 0
    finally:
        await database.dispose()
    print(f"Administrador creado: {data.email} (organización «{data.org_name}»).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Crea el administrador inicial de Cronobit.")
    parser.add_argument("--email")
    parser.add_argument("--name")
    parser.add_argument("--org", dest="org_name")
    args = parser.parse_args()

    try:
        data = BootstrapIn(
            email=ask("Email", args.email),
            name=ask("Nombre", args.name),
            org_name=ask("Nombre de la organización", args.org_name),
            password=ask_password(),
        )
    except ValidationError as exc:
        for error in exc.errors():
            print(f"Dato inválido en «{error['loc'][0]}»: {error['msg']}", file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nCancelado: no se creó el administrador.", file=sys.stderr)
        return 1
    return asyncio.run(create_admin(data))


if __name__ == "__main__":
    sys.exit(main())
