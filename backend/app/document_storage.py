"""Transactional file helpers for PostgreSQL LargeBinary columns."""
from fastapi import HTTPException


def store_bytes(db, record, content):
    if not isinstance(content, bytes) or not content:
        raise ValueError("El contenido del archivo debe ser bytes no vacíos.")
    record.contenido = content
    db.add(record)
    return record


def read_bytes(record):
    content = record.contenido
    if content is None:
        if getattr(record, "bucket", None) not in (None, "postgresql"):
            raise HTTPException(410, "El archivo histórico requiere importarse a PostgreSQL antes de descargarlo.")
        raise HTTPException(404, "El archivo no está disponible en PostgreSQL.")
    return content


def delete_bytes(db, record):
    db.delete(record)
