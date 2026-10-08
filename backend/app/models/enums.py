import enum
from typing import Any

from sqlalchemy import Enum


def str_enum(enum_cls: type[enum.StrEnum], name: str, length: int = 20) -> Enum:
    """VARCHAR + CHECK constraint storing the enum values (see ADR 0002)."""

    def values(members: Any) -> list[str]:
        return [member.value for member in members]

    return Enum(
        enum_cls,
        native_enum=False,
        create_constraint=True,
        length=length,
        name=name,
        values_callable=values,
    )
