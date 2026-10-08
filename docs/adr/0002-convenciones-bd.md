# ADR 0002 — Convenciones de base de datos

- **Estado:** aceptado
- **Fecha:** 2026-10-06

## Contexto
Las tablas van a crecer en cada fase y las migraciones deben ser predecibles para quien autoaloje Cronobit.

## Decisión
- **Claves primarias UUIDv7** (`app/db/ids.py::new_id`). Ordenadas en el tiempo, se pueden generar en el cliente (offline e idempotencia). Excepción: tablas internas de alto volumen sin exposición en la API (p. ej. `login_attempts`) usan `bigint` autoincremental.
- **Fechas** siempre `timestamptz` (UTC). En SQLAlchemy, todo `Mapped[datetime]` se mapea a `DateTime(timezone=True)`.
- **Enumeraciones** como `varchar` + `CHECK`, no como tipos `ENUM` nativos de Postgres: agregar un valor es una migración simple y reversible.
- **Nombres de restricciones** con convención fija (`pk_`, `fk_`, `uq_`, `ix_`, `ck_`), definida en `app/db/base.py`, para que Alembic genere nombres estables.
- **Emails** con `citext` (únicos sin importar mayúsculas).
- **Valores por defecto** en el servidor (`server_default`) cuando tienen sentido fuera del ORM (scripts, SQL manual).
- Las migraciones autogeneradas se revisan a mano antes de aceptarlas (Alembic duplica los `CHECK` de enumeraciones no nativas).

## Consecuencias
- Los tests corren contra PostgreSQL 16 real (testcontainers o `TEST_DATABASE_URL`) aplicando las migraciones, así que cada migración queda probada.
