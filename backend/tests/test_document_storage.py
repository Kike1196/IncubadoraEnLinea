"""PostgreSQL LargeBinary storage, read, delete and transaction tests."""
import unittest
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import Column, LargeBinary, select
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.inspection import inspect
from sqlalchemy.orm import declarative_base, deferred, Session
from sqlalchemy import create_engine

from app.config import settings
from app.database_url import normalized_database_url
from app.document_storage import delete_bytes, read_bytes, store_bytes


class DocumentStorageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        url = normalized_database_url(settings.database_url)
        if url.host not in {"localhost", "127.0.0.1", "::1", "db"} or (url.host or "").endswith(".neon.tech"):
            raise RuntimeError("Las pruebas de almacenamiento requieren un PostgreSQL local aislado.")
        cls.engine = create_engine(url)
        cls.Base = declarative_base()
        cls.table_name = "test_binary_" + uuid4().hex
        cls.Record = type("StorageTestRecord", (cls.Base,), {
            "__tablename__": cls.table_name,
            "id": Column(UUID(as_uuid=True), primary_key=True),
            "contenido": deferred(Column(LargeBinary, nullable=True)),
        })
        cls.Base.metadata.create_all(cls.engine)

    @classmethod
    def tearDownClass(cls):
        cls.Base.metadata.drop_all(cls.engine)
        cls.engine.dispose()

    def test_write_read_and_defer_binary_until_needed(self):
        content = b"%PDF-1.4 PostgreSQL storage test"
        key = uuid4()
        with Session(self.engine) as db:
            row = self.Record(id=key)
            store_bytes(db, row, content)
            db.commit()
        with Session(self.engine) as db:
            row = db.scalar(select(self.Record).where(self.Record.id == key))
            self.assertIn("contenido", inspect(row).unloaded)
            self.assertEqual(read_bytes(row), content)

    def test_rollback_and_delete_are_transactional(self):
        key = uuid4()
        with Session(self.engine) as db:
            store_bytes(db, self.Record(id=key), b"temporary")
            db.rollback()
        with Session(self.engine) as db:
            self.assertIsNone(db.get(self.Record, key))
            row = self.Record(id=key)
            store_bytes(db, row, b"persistent")
            db.commit()
            delete_bytes(db, row)
            db.rollback()
        with Session(self.engine) as db:
            row = db.get(self.Record, key)
            self.assertEqual(read_bytes(row), b"persistent")
            delete_bytes(db, row)
            db.commit()
        with Session(self.engine) as db:
            self.assertIsNone(db.get(self.Record, key))

    def test_rejects_non_binary_or_empty_content(self):
        with Session(self.engine) as db:
            row = self.Record(id=uuid4())
            for content in (None, "", b""):
                with self.subTest(content=content), self.assertRaises(ValueError):
                    store_bytes(db, row, content)

    def test_external_legacy_reference_without_bytes_returns_gone(self):
        class LegacyRecord:
            contenido = None
            bucket = "legacy-storage"

        with self.assertRaises(HTTPException) as error:
            read_bytes(LegacyRecord())
        self.assertEqual(error.exception.status_code, 410)
