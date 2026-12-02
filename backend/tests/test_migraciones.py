"""Prueba de integración: requiere PostgreSQL y permiso CREATE DATABASE.

Ejecutar desde backend: python -m unittest discover -s tests -v
"""
import base64
import json
import os
import subprocess
import unittest
import uuid

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, configure_mappers

from app.config import settings
from app.database import Base
from app.models import Usuario, RolUsuario, Proyecto, IntegranteProyecto, Documento, HistorialEstatus


class MigracionesTest(unittest.TestCase):
    def test_esquema_nuevo_y_legacy(self):
        source_url = make_url(settings.database_url)
        if source_url.host not in {"localhost", "127.0.0.1", "::1", "db"} or (source_url.host or "").endswith(".neon.tech"):
            self.fail("Las pruebas de migración requieren un PostgreSQL local aislado.")
        name = "test_incubadora_" + uuid.uuid4().hex
        admin = create_engine(source_url, isolation_level="AUTOCOMMIT")
        engine = None
        created = False
        try:
            with admin.connect() as connection:
                connection.execute(text(f'CREATE DATABASE "{name}"'))
            created = True
            url = make_url(settings.database_url).set(database=name)
            engine = create_engine(url)
            env = dict(os.environ, DATABASE_URL=url.render_as_string(hide_password=False))

            def migrate(*args):
                subprocess.run(["alembic", *args], env=env, check=True, capture_output=True, text=True)

            migrate("upgrade", "637ddccf1603")
            legacy_user_id, legacy_registration_id = uuid.uuid4(), uuid.uuid4()
            legacy_content = b"%PDF-1.4 migration fixture"
            legacy_files = {
                "principal.rfc": {
                    "name": "rfc.pdf",
                    "data": base64.b64encode(legacy_content).decode("ascii"),
                    "tipo": "application/pdf",
                    "size": len(legacy_content),
                },
                "principal.legacy": {
                    "name": "historico.pdf",
                    "bucket": "legacy-reference",
                    "key": "preserved/key",
                    "tipo": "application/pdf",
                    "size": 20,
                },
            }
            with Session(engine) as session:
                session.add(Usuario(
                    id=legacy_user_id, nombre="Fixture migración",
                    correo=f"{legacy_user_id}@example.test", password_hash="test",
                    rol=RolUsuario.estudiante,
                ))
                session.flush()
                session.execute(text("""
                    INSERT INTO registros_iniciales
                        (id, "user", datos, administracion, archivos, estatus, observaciones, historial)
                    VALUES (:id, :user, CAST(:datos AS JSON), CAST(:administracion AS JSON),
                            CAST(:archivos AS JSON), 'Borrador', '', CAST('[]' AS JSON))
                """), {
                    "id": legacy_registration_id, "user": legacy_user_id,
                    "datos": "{}", "administracion": "{}", "archivos": json.dumps(legacy_files),
                })
                session.commit()

            migrate("upgrade", "head")
            with engine.connect() as connection:
                migrated = connection.execute(text("""
                    SELECT requisito, nombre, tipo, tamano, contenido
                    FROM anexos_registro_inicial WHERE registro_id = :id
                """), {"id": legacy_registration_id}).one()
                self.assertEqual(migrated._mapping["requisito"], "principal.rfc")
                self.assertEqual(migrated._mapping["nombre"], "rfc.pdf")
                self.assertEqual(migrated._mapping["tipo"], "application/pdf")
                self.assertEqual(migrated._mapping["tamano"], len(legacy_content))
                self.assertEqual(bytes(migrated._mapping["contenido"]), legacy_content)
                migrated_json = connection.execute(text(
                    'SELECT archivos FROM registros_iniciales WHERE id = :id'
                ), {"id": legacy_registration_id}).scalar_one()
                self.assertNotIn("data", migrated_json["principal.rfc"])
                self.assertEqual(migrated_json["principal.legacy"]["key"], "preserved/key")

            migrate("downgrade", "a8c21f5d903e")
            with engine.connect() as connection:
                self.assertFalse(connection.scalar(text(
                    "SELECT to_regclass('public.calculos_economicos_incubadora') IS NOT NULL"
                )))
                self.assertFalse(connection.scalar(text(
                    "SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name = 'expedientes_incubadora' AND column_name = 'etapa')"
                )))
            migrate("upgrade", "head")
            with engine.connect() as connection:
                self.assertEqual(connection.scalar(text("SELECT count(*) FROM ruta_pasos_catalogo")), 25)

            migrate("downgrade", "637ddccf1603")
            with engine.connect() as connection:
                restored = connection.execute(text(
                    'SELECT archivos FROM registros_iniciales WHERE id = :id'
                ), {"id": legacy_registration_id}).scalar_one()
                self.assertEqual(base64.b64decode(restored["principal.rfc"]["data"]), legacy_content)
                self.assertEqual(restored["principal.legacy"]["key"], "preserved/key")
            migrate("upgrade", "head")
            with engine.begin() as connection:
                connection.execute(text("DELETE FROM registros_iniciales WHERE id = :id"), {"id": legacy_registration_id})
                connection.execute(text("DELETE FROM usuarios WHERE id = :id"), {"id": legacy_user_id})

            configure_mappers()
            with engine.connect() as connection:
                self.assertEqual(compare_metadata(MigrationContext.configure(connection), Base.metadata), [])
            with Session(engine) as session:
                from app.models import AuditoriaAcceso
                audit_id = uuid.uuid4()
                session.add(AuditoriaAcceso(id=audit_id, actor_id=uuid.uuid4(), entidad='prueba_sintetica', registro_id='rollback', operacion='crear', campos=['nombre']))
                session.commit()
                with self.assertRaises(subprocess.CalledProcessError):
                    migrate('downgrade', '526ccbbe0502')
                self.assertEqual(session.scalar(text('SELECT count(*) FROM auditoria_acceso')), 1)
                # Remove only this synthetic fixture from the isolated database to test empty rollback.
                session.execute(text('DELETE FROM auditoria_acceso WHERE id = :id'), {'id': audit_id})
                session.commit()
                from app.models import PreguntaFrecuente
                faq = PreguntaFrecuente(seccion='incubadora', pregunta='Prueba de conservación', respuesta='Datos sintéticos', orden=0)
                session.add(faq)
                session.commit()
                with self.assertRaises(subprocess.CalledProcessError):
                    migrate('downgrade', '0c7df40d5311')
                self.assertEqual(session.scalar(text('SELECT count(*) FROM preguntas_frecuentes')), 1)
                session.delete(faq)
                session.commit()
                from app.models.innovatec import ConvocatoriaInnovaTec
                call = ConvocatoriaInnovaTec(anio=2026, datos={})
                session.add(call)
                session.commit()
                with self.assertRaises(subprocess.CalledProcessError):
                    migrate('downgrade', '3a608b5c8533')
                self.assertEqual(session.scalar(text('SELECT count(*) FROM convocatorias_innovatec')), 1)
                self.assertEqual(session.scalar(text('SELECT version_num FROM alembic_version')), ScriptDirectory.from_config(Config('alembic.ini')).get_current_head())
                # Only this synthetic record is removed to test the empty-table rollback below.
                session.delete(call)
                session.commit()
                user = Usuario(nombre="Prueba", correo="prueba@example.test", password_hash="test", rol=RolUsuario.estudiante)
                project = Proyecto(nombre="Prueba", propietario=user)
                session.add(project)
                session.commit()
                user_id, project_id = user.id, project.id
                with self.assertRaises(IntegrityError):
                    session.execute(text("UPDATE proyectos SET progreso = 101 WHERE id = :id"), {"id": project_id})
                session.rollback()
                session.add(Usuario(nombre="Duplicado", correo="PRUEBA@example.test", password_hash="test", rol=RolUsuario.estudiante))
                with self.assertRaises(IntegrityError):
                    session.commit()
                session.rollback()
                session.add(IntegranteProyecto(proyecto_id=project_id, usuario_id=user_id))
                session.commit()
                session.add(IntegranteProyecto(proyecto_id=project_id, usuario_id=user_id))
                with self.assertRaises(IntegrityError):
                    session.commit()
                session.rollback()
                session.add(IntegranteProyecto(proyecto_id=uuid.uuid4(), usuario_id=user_id))
                with self.assertRaises(IntegrityError):
                    session.commit()
                session.rollback()
                session.add_all([
                    Documento(proyecto_id=project_id, subido_por_id=user_id, nombre="Plan.pdf", tipo="plan", bucket="test", clave_archivo="plan.pdf"),
                    HistorialEstatus(proyecto_id=project_id, cambiado_por_id=user_id, estatus_nuevo="En revisión"),
                ])
                session.commit()
            migrate("downgrade", "8881ea422f6a")
            # Reproduce la instalación previa: revisión vacía y tablas con datos.
            migrate("upgrade", "head")
            with engine.connect() as connection:
                self.assertEqual(connection.scalar(text("SELECT count(*) FROM usuarios")), 1)
                self.assertEqual(connection.scalar(text("SELECT count(*) FROM proyectos")), 1)
                self.assertEqual(compare_metadata(MigrationContext.configure(connection), Base.metadata), [])
        finally:
            if engine is not None:
                engine.dispose()
            if created:
                with admin.connect() as connection:
                    connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
            admin.dispose()
