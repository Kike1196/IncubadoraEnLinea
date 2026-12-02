"""Normaliza los anexos del registro inicial en PostgreSQL.

Revision ID: a8c21f5d903e
Revises: 637ddccf1603
"""
import base64
import binascii
import uuid

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "a8c21f5d903e"
down_revision = "637ddccf1603"
branch_labels = None
depends_on = None


_MIME_BY_EXTENSION = {
    "pdf": ("application/pdf", b"%PDF-"),
    "png": ("image/png", b"\x89PNG\r\n\x1a\n"),
    "jpg": ("image/jpeg", b"\xff\xd8\xff"),
    "jpeg": ("image/jpeg", b"\xff\xd8\xff"),
}


def _decode_legacy(registration_id, requirement, item):
    name = item.get("name")
    encoded = item.get("data")
    if not isinstance(name, str) or not name or len(name) > 240 or not isinstance(encoded, str):
        raise RuntimeError(f"Anexo histórico no válido: registro {registration_id}, requisito {requirement}.")
    extension = name.lower().rsplit(".", 1)[-1]
    mime_signature = _MIME_BY_EXTENSION.get(extension)
    if not mime_signature:
        raise RuntimeError(f"Tipo histórico no compatible: registro {registration_id}, requisito {requirement}.")
    try:
        content = base64.b64decode(encoded.split(",")[-1], validate=True)
    except (ValueError, binascii.Error) as error:
        raise RuntimeError(f"Base64 histórico no válido: registro {registration_id}, requisito {requirement}.") from error
    mime, signature = mime_signature
    if not 0 < len(content) <= 2 * 1024 * 1024 or not content.startswith(signature):
        raise RuntimeError(f"Contenido histórico no válido: registro {registration_id}, requisito {requirement}.")
    return name, mime, content


def upgrade():
    op.create_table(
        "anexos_registro_inicial",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("registro_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requisito", sa.String(length=160), nullable=False),
        sa.Column("nombre", sa.String(length=240), nullable=False),
        sa.Column("tipo", sa.String(length=160), nullable=False),
        sa.Column("tamano", sa.Integer(), nullable=False),
        sa.Column("contenido", sa.LargeBinary(), nullable=False),
        sa.Column("creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("tamano BETWEEN 1 AND 2097152", name="ck_anexo_registro_tamano"),
        sa.CheckConstraint("tipo IN ('application/pdf', 'image/png', 'image/jpeg')", name="ck_anexo_registro_tipo"),
        sa.ForeignKeyConstraint(["registro_id"], ["registros_iniciales.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("registro_id", "requisito", name="uq_anexo_registro_requisito"),
    )

    bind = op.get_bind()
    registrations = sa.table(
        "registros_iniciales",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("archivos", postgresql.JSON()),
    )
    annexes = sa.table(
        "anexos_registro_inicial",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("registro_id", postgresql.UUID(as_uuid=True)),
        sa.column("requisito", sa.String()),
        sa.column("nombre", sa.String()),
        sa.column("tipo", sa.String()),
        sa.column("tamano", sa.Integer()),
        sa.column("contenido", sa.LargeBinary()),
    )
    rows = bind.execute(
        sa.select(registrations.c.id, registrations.c.archivos).execution_options(stream_results=True)
    ).yield_per(100)
    for registration_id, files in rows:
        if not isinstance(files, dict):
            raise RuntimeError(f"El JSON de anexos no es un objeto: registro {registration_id}.")
        updated = dict(files)
        changed = False
        for requirement, item in files.items():
            if not isinstance(item, dict) or "data" not in item:
                continue
            if not isinstance(requirement, str) or len(requirement) > 160:
                raise RuntimeError(f"Clave de anexo histórica no válida: registro {registration_id}.")
            name, mime, content = _decode_legacy(registration_id, requirement, item)
            bind.execute(annexes.insert().values(
                id=uuid.uuid4(), registro_id=registration_id, requisito=requirement,
                nombre=name, tipo=mime, tamano=len(content), contenido=content,
            ))
            updated[requirement] = {
                **{key: value for key, value in item.items() if key != "data"},
                "name": name, "tipo": mime, "size": len(content),
            }
            changed = True
        if changed:
            bind.execute(registrations.update().where(registrations.c.id == registration_id).values(archivos=updated))


def downgrade():
    bind = op.get_bind()
    registrations = sa.table(
        "registros_iniciales",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("archivos", postgresql.JSON()),
    )
    annexes = sa.table(
        "anexos_registro_inicial",
        sa.column("registro_id", postgresql.UUID(as_uuid=True)),
        sa.column("requisito", sa.String()),
        sa.column("nombre", sa.String()),
        sa.column("tipo", sa.String()),
        sa.column("tamano", sa.Integer()),
        sa.column("contenido", sa.LargeBinary()),
    )
    original = {
        registration_id: dict(files or {})
        for registration_id, files in bind.execute(
            sa.select(registrations.c.id, registrations.c.archivos)
        )
    }
    for registration_id, requirement, name, mime, size, content in bind.execute(sa.select(
        annexes.c.registro_id, annexes.c.requisito, annexes.c.nombre,
        annexes.c.tipo, annexes.c.tamano, annexes.c.contenido,
    )):
        if len(content) != size:
            raise RuntimeError(f"El tamaño del anexo cambió: registro {registration_id}, requisito {requirement}.")
        original.setdefault(registration_id, {})[requirement] = {
            "name": name, "tipo": mime, "size": size,
            "data": base64.b64encode(content).decode("ascii"),
        }
    for registration_id, files in original.items():
        bind.execute(registrations.update().where(registrations.c.id == registration_id).values(archivos=files))
    op.drop_table("anexos_registro_inicial")
