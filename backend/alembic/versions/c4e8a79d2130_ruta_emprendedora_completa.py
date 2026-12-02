"""Ruta emprendedora: calculadora, rutas, tareas, evidencias y notificaciones.

Revision ID: c4e8a79d2130
Revises: a8c21f5d903e
"""
from alembic import op
import sqlalchemy as sa


revision = 'c4e8a79d2130'
down_revision = 'a8c21f5d903e'
branch_labels = None
depends_on = None


ROUTE_STEPS = [
    ('N1', 'normal', 'Problema, solución y propuesta de valor', 'Describir el problema y la solución.', 'Problema y propuesta expresados en una frase verificable.', 1),
    ('N2', 'normal', 'Cliente y mercado', 'Identificar segmento prioritario y alternativas.', 'Segmento prioritario y principales alternativas identificados.', 2),
    ('N3', 'normal', 'Modelo de negocio', 'Definir ingresos, recursos y actividades.', 'Forma de generar ingresos y recursos/actividades básicas definidos.', 3),
    ('N4', 'normal', 'Validación comercial', 'Registrar entrevistas, pruebas, preventas, pilotos u otra evidencia.', 'Existe evidencia inicial de validación.', 4),
    ('N5', 'normal', 'Revisión económica', 'Actualizar la calculadora después de validar.', 'Calculadora actualizada con supuestos posteriores a validación.', 5),
    ('N6', 'normal', 'Ventas y comercialización', 'Definir canal, oferta y acción de prospección.', 'Canal, oferta, acción e indicador definidos.', 6),
    ('N7', 'normal', 'Preparación para formalización', 'Revisar información mínima para la ruta común.', 'Proyecto preparado para iniciar formalización.', 7),
    ('T1', 'tecnologica', 'Problema, aplicación y usuario', 'Precisar el problema y el usuario prioritario.', 'Caso de uso prioritario definido.', 1),
    ('T2', 'tecnologica', 'Estado de desarrollo', 'Indicar si es idea, prueba de concepto, prototipo, piloto o producto.', 'Estado de desarrollo clasificado.', 2),
    ('T3', 'tecnologica', 'Validación técnica', 'Definir prueba, responsable, criterio de éxito y evidencia.', 'Prueba técnica y criterio de éxito definidos con responsable y evidencia.', 3),
    ('T4', 'tecnologica', 'Validación comercial', 'Definir hipótesis de cliente, prueba y resultado.', 'Hipótesis, prueba y resultado comercial registrados.', 4),
    ('T5', 'tecnologica', 'Propiedad intelectual y confidencialidad', 'Inventariar activos tecnológicos y decidir si requiere canalización.', 'Activos inventariados y decisión de canalización registrada.', 5),
    ('T6', 'tecnologica', 'Regulación y certificación', 'Identificar normas, permisos o certificaciones potenciales.', 'Requisitos identificados o no-aplicación justificada.', 6),
    ('T7', 'tecnologica', 'Modelo de negocio tecnológico', 'Elegir venta, servicio, licencia, suscripción, integración u otro.', 'Modelo de negocio tecnológico definido.', 7),
    ('T8', 'tecnologica', 'Escalamiento', 'Registrar brechas de producción, software, infraestructura, proveedores, soporte o talento.', 'Brechas de escalamiento registradas.', 8),
    ('T9', 'tecnologica', 'Financiamiento tecnológico', 'Definir monto, destino y fuente cuando aplique.', 'Monto, destino y fuente definidos o no-aplicación justificada.', 9),
    ('T10', 'tecnologica', 'Preparación para formalización', 'Preparar el paso a la ruta común o identificar canalizaciones pendientes.', 'Proyecto listo para formalización o con canalización pendiente identificada.', 10),
    ('F1', 'comun', 'Identidad jurídica', 'Definir persona física o moral y si existen socios.', 'Ruta PF/PM y dudas para especialista registradas.', 1),
    ('F2', 'comun', 'Fiscal', 'Revisar RFC, facturación, obligaciones y medios electrónicos.', 'Ruta fiscal general y canalización cuando corresponda.', 2),
    ('F3', 'comun', 'Marca y propiedad intelectual', 'Revisar marca y activos susceptibles de protección.', 'Decisión de revisión/protección y evidencia registrada.', 3),
    ('F4', 'comun', 'Establecimiento', 'Revisar uso, funcionamiento y protección civil cuando exista local.', 'Requisitos del establecimiento revisados o no-aplicación justificada.', 4),
    ('F5', 'comun', 'Trabajadores', 'Activar revisión laboral y de seguridad social cuando se contrate personal.', 'Ruta laboral y de seguridad social revisada o no-aplicación justificada.', 5),
    ('F6', 'comun', 'Datos personales', 'Identificar si recopila datos identificables y definir controles.', 'Privacidad y controles revisados o no-aplicación justificada.', 6),
    ('F7', 'comun', 'Regulación sectorial', 'Identificar permisos y autoridad/organismo aplicable.', 'Autoridad identificada o no-aplicación justificada.', 7),
    ('F8', 'comun', 'Cierre', 'Revisar pendientes críticos, responsables, evidencias y próxima revisión.', 'Checklist final y decisión de seguimiento/cierre documentados.', 8),
]


def upgrade() -> None:
    op.add_column('expedientes_incubadora', sa.Column('etapa', sa.String(40), server_default='registrado', nullable=False))
    op.add_column('expedientes_incubadora', sa.Column('etapa_previa', sa.String(40), nullable=True))
    op.create_check_constraint(
        'ck_expediente_etapa', 'expedientes_incubadora',
        "etapa IN ('registrado','diagnostico','revision_economica','en_desarrollo','en_validacion','en_validacion_tecnologica','en_formalizacion','en_operacion','canalizado','pausado','abandonado','concluido')",
    )
    op.add_column('configuracion_incubadora', sa.Column('umbral_margen', sa.Numeric(5, 2), server_default='10', nullable=False))
    op.add_column('configuracion_incubadora', sa.Column('recuperacion_meses_max', sa.Integer(), server_default='36', nullable=False))
    op.create_check_constraint('ck_inc_umbral_margen', 'configuracion_incubadora', 'umbral_margen BETWEEN 0 AND 100')
    op.create_check_constraint('ck_inc_recuperacion_meses', 'configuracion_incubadora', 'recuperacion_meses_max BETWEEN 1 AND 600')
    op.add_column('atenciones_incubadora', sa.Column('evidencia_esperada', sa.String(1000), server_default='', nullable=False))
    op.add_column('canalizaciones_incubadora', sa.Column('informacion_requerida', sa.String(3000), server_default='', nullable=False))
    op.add_column('canalizaciones_incubadora', sa.Column('resultado_esperado', sa.String(3000), server_default='', nullable=False))
    op.add_column('canalizaciones_incubadora', sa.Column('tipo_necesidad', sa.String(120), server_default='', nullable=False))
    op.add_column('canalizaciones_incubadora', sa.Column('fecha_objetivo', sa.Date(), nullable=True))
    op.add_column('canalizaciones_incubadora', sa.Column('estado', sa.String(20), server_default='abierta', nullable=False))
    op.add_column('canalizaciones_incubadora', sa.Column('motivo_cancelacion', sa.String(3000), server_default='', nullable=False))
    op.add_column('canalizaciones_incubadora', sa.Column('siguiente_accion', sa.String(3000), server_default='', nullable=False))
    op.add_column('canalizaciones_incubadora', sa.Column('cerrada_en', sa.DateTime(timezone=True), nullable=True))
    op.add_column('canalizaciones_incubadora', sa.Column('cerrada_por', sa.UUID(), nullable=True))
    op.create_foreign_key('fk_canalizacion_cerrada_por_usuario', 'canalizaciones_incubadora', 'usuarios', ['cerrada_por'], ['id'])
    op.create_check_constraint('ck_canalizacion_estado', 'canalizaciones_incubadora', "estado IN ('abierta','cerrada','cancelada')")
    op.create_check_constraint('ck_canalizacion_resultado_cierre', 'canalizaciones_incubadora', "estado != 'cerrada' OR length(btrim(resultado)) > 0")
    op.create_check_constraint('ck_canalizacion_motivo_cancelacion', 'canalizaciones_incubadora', "estado != 'cancelada' OR length(btrim(motivo_cancelacion)) > 0")
    op.execute("UPDATE canalizaciones_incubadora SET estado = 'cerrada', cerrada_en = now() WHERE length(btrim(resultado)) > 0")

    op.create_table(
        'calculos_economicos_incubadora',
        sa.Column('proyecto_id', sa.UUID(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('inversion_inicial', sa.Numeric(14, 2), nullable=False),
        sa.Column('costos_fijos', sa.Numeric(14, 2), nullable=False),
        sa.Column('costo_variable_unitario', sa.Numeric(14, 2), nullable=False),
        sa.Column('precio_venta', sa.Numeric(14, 2), nullable=False),
        sa.Column('unidades_estimadas', sa.Integer(), nullable=False),
        sa.Column('observaciones', sa.String(500), server_default='', nullable=False),
        sa.Column('ingreso_mensual', sa.Numeric(14, 2), nullable=False),
        sa.Column('costo_variable_mensual', sa.Numeric(14, 2), nullable=False),
        sa.Column('costo_total_mensual', sa.Numeric(14, 2), nullable=False),
        sa.Column('utilidad_mensual', sa.Numeric(14, 2), nullable=False),
        sa.Column('contribucion_unitaria', sa.Numeric(14, 2), nullable=False),
        sa.Column('punto_equilibrio_unidades', sa.Numeric(14, 3), nullable=True),
        sa.Column('margen_porcentaje', sa.Numeric(8, 3), nullable=True),
        sa.Column('meses_recuperacion', sa.Numeric(12, 2), nullable=True),
        sa.Column('semaforo', sa.String(12), nullable=False),
        sa.Column('creado_por', sa.UUID(), nullable=False),
        sa.Column('creado_en', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('id', sa.UUID(), nullable=False),
        sa.CheckConstraint('version >= 1', name='ck_calculo_version'),
        sa.CheckConstraint("semaforo IN ('rojo','amarillo','verde')", name='ck_calculo_semaforo'),
        sa.CheckConstraint('inversion_inicial >= 0 AND costos_fijos >= 0 AND costo_variable_unitario >= 0 AND precio_venta > 0 AND unidades_estimadas >= 0', name='ck_calculo_entradas'),
        sa.ForeignKeyConstraint(['proyecto_id'], ['proyectos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['creado_por'], ['usuarios.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('proyecto_id', 'version', name='uq_calculo_proyecto_version'),
    )
    op.create_index('ix_calculos_economicos_incubadora_proyecto_id', 'calculos_economicos_incubadora', ['proyecto_id'])

    op.create_table(
        'clasificaciones_incubadora',
        sa.Column('proyecto_id', sa.UUID(), nullable=False),
        sa.Column('tipo_solicitado', sa.String(30), nullable=False),
        sa.Column('respuesta_tecnologia', sa.Boolean(), nullable=True),
        sa.Column('respuesta_prototipo', sa.Boolean(), nullable=True),
        sa.Column('respuesta_propiedad_intelectual', sa.Boolean(), nullable=True),
        sa.Column('tipo_sugerido', sa.String(30), nullable=True),
        sa.Column('tipo_confirmado', sa.String(30), nullable=True),
        sa.Column('motivo_cambio', sa.String(3000), server_default='', nullable=False),
        sa.Column('revisado_por', sa.UUID(), nullable=True),
        sa.Column('revisado_en', sa.DateTime(timezone=True), nullable=True),
        sa.Column('version', sa.Integer(), server_default='1', nullable=False),
        sa.Column('historial', sa.JSON(), server_default='[]', nullable=False),
        sa.Column('actualizado_por', sa.UUID(), nullable=False),
        sa.Column('actualizado_en', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('id', sa.UUID(), nullable=False),
        sa.CheckConstraint("tipo_solicitado IN ('normal','base_tecnologica','no_seguro')", name='ck_clasificacion_solicitado'),
        sa.CheckConstraint("tipo_sugerido IS NULL OR tipo_sugerido IN ('normal','base_tecnologica')", name='ck_clasificacion_sugerido'),
        sa.CheckConstraint("tipo_confirmado IS NULL OR tipo_confirmado IN ('normal','base_tecnologica')", name='ck_clasificacion_confirmado'),
        sa.ForeignKeyConstraint(['proyecto_id'], ['proyectos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['actualizado_por'], ['usuarios.id']),
        sa.ForeignKeyConstraint(['revisado_por'], ['usuarios.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('proyecto_id', name='uq_clasificacion_proyecto'),
    )

    op.create_table(
        'ruta_pasos_catalogo',
        sa.Column('clave', sa.String(12), nullable=False),
        sa.Column('ruta', sa.String(20), nullable=False),
        sa.Column('titulo', sa.String(180), nullable=False),
        sa.Column('contenido', sa.String(3000), nullable=False),
        sa.Column('criterio_salida', sa.String(3000), nullable=False),
        sa.Column('orden', sa.Integer(), nullable=False),
        sa.Column('obligatorio', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('activo', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('version', sa.Integer(), server_default='1', nullable=False),
        sa.Column('historial', sa.JSON(), server_default='[]', nullable=False),
        sa.CheckConstraint("ruta IN ('normal','tecnologica','comun')", name='ck_ruta_catalogo_ruta'),
        sa.CheckConstraint('orden BETWEEN 1 AND 1000', name='ck_ruta_catalogo_orden'),
        sa.PrimaryKeyConstraint('clave'),
    )
    op.create_index('ix_ruta_pasos_catalogo_ruta', 'ruta_pasos_catalogo', ['ruta'])
    op.bulk_insert(
        sa.table('ruta_pasos_catalogo',
                 sa.column('clave', sa.String), sa.column('ruta', sa.String),
                 sa.column('titulo', sa.String), sa.column('contenido', sa.String),
                 sa.column('criterio_salida', sa.String), sa.column('orden', sa.Integer),
                 sa.column('obligatorio', sa.Boolean), sa.column('activo', sa.Boolean),
                 sa.column('version', sa.Integer), sa.column('historial', sa.JSON)),
        [{'clave': key, 'ruta': route, 'titulo': title, 'contenido': content,
          'criterio_salida': criterion, 'orden': order, 'obligatorio': True,
          'activo': True, 'version': 1, 'historial': []}
         for key, route, title, content, criterion, order in ROUTE_STEPS],
    )

    op.create_table(
        'pasos_ruta_incubadora',
        sa.Column('proyecto_id', sa.UUID(), nullable=False),
        sa.Column('paso_clave', sa.String(12), nullable=False),
        sa.Column('estado', sa.String(24), server_default='pendiente', nullable=False),
        sa.Column('justificacion', sa.String(3000), server_default='', nullable=False),
        sa.Column('documento_id', sa.UUID(), nullable=True),
        sa.Column('evidencia_url', sa.String(2000), server_default='', nullable=False),
        sa.Column('evidencia_texto', sa.String(3000), server_default='', nullable=False),
        sa.Column('observacion_revision', sa.String(3000), server_default='', nullable=False),
        sa.Column('actualizado_por', sa.UUID(), nullable=False),
        sa.Column('actualizado_en', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('version', sa.Integer(), server_default='1', nullable=False),
        sa.Column('historial', sa.JSON(), server_default='[]', nullable=False),
        sa.CheckConstraint("estado IN ('pendiente','en_curso','en_revision','completado','no_aplica','requiere_correccion')", name='ck_paso_ruta_estado'),
        sa.CheckConstraint("estado != 'no_aplica' OR length(btrim(justificacion)) > 0", name='ck_paso_ruta_no_aplica'),
        sa.ForeignKeyConstraint(['proyecto_id'], ['proyectos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['paso_clave'], ['ruta_pasos_catalogo.clave']),
        sa.ForeignKeyConstraint(['documento_id'], ['documentos.id']),
        sa.ForeignKeyConstraint(['actualizado_por'], ['usuarios.id']),
        sa.PrimaryKeyConstraint('proyecto_id', 'paso_clave'),
    )

    op.create_table(
        'tareas_incubadora',
        sa.Column('proyecto_id', sa.UUID(), nullable=False),
        sa.Column('atencion_id', sa.UUID(), nullable=True),
        sa.Column('titulo', sa.String(180), nullable=False),
        sa.Column('descripcion', sa.String(3000), server_default='', nullable=False),
        sa.Column('responsable_id', sa.UUID(), nullable=False),
        sa.Column('fecha_objetivo', sa.Date(), nullable=False),
        sa.Column('evidencia_esperada', sa.String(1000), nullable=False),
        sa.Column('estado', sa.String(20), server_default='pendiente', nullable=False),
        sa.Column('motivo_cancelacion', sa.String(3000), server_default='', nullable=False),
        sa.Column('obligatoria', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('creado_por', sa.UUID(), nullable=False),
        sa.Column('creado_en', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('actualizado_en', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('version', sa.Integer(), server_default='1', nullable=False),
        sa.Column('historial', sa.JSON(), server_default='[]', nullable=False),
        sa.Column('id', sa.UUID(), nullable=False),
        sa.CheckConstraint("estado IN ('pendiente','en_proceso','completada','cancelada')", name='ck_tarea_incubadora_estado'),
        sa.CheckConstraint('length(btrim(titulo)) BETWEEN 1 AND 180', name='ck_tarea_incubadora_titulo'),
        sa.CheckConstraint('length(btrim(evidencia_esperada)) BETWEEN 1 AND 1000', name='ck_tarea_incubadora_evidencia'),
        sa.CheckConstraint("estado != 'cancelada' OR length(btrim(motivo_cancelacion)) > 0", name='ck_tarea_incubadora_cancelacion'),
        sa.ForeignKeyConstraint(['proyecto_id'], ['proyectos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['atencion_id'], ['atenciones_incubadora.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['responsable_id'], ['usuarios.id']),
        sa.ForeignKeyConstraint(['creado_por'], ['usuarios.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_tareas_incubadora_proyecto_id', 'tareas_incubadora', ['proyecto_id'])
    op.create_index('ix_tareas_incubadora_atencion_id', 'tareas_incubadora', ['atencion_id'])
    op.create_index('ix_tareas_incubadora_responsable_id', 'tareas_incubadora', ['responsable_id'])
    op.create_index('ix_tareas_incubadora_fecha_objetivo', 'tareas_incubadora', ['fecha_objetivo'])

    op.create_table(
        'evidencias_tareas_incubadora',
        sa.Column('tarea_id', sa.UUID(), nullable=False),
        sa.Column('documento_id', sa.UUID(), nullable=True),
        sa.Column('enlace', sa.String(2000), server_default='', nullable=False),
        sa.Column('nota', sa.String(3000), server_default='', nullable=False),
        sa.Column('estado', sa.String(24), server_default='pendiente', nullable=False),
        sa.Column('enviado_por', sa.UUID(), nullable=False),
        sa.Column('revisado_por', sa.UUID(), nullable=True),
        sa.Column('comentario_revision', sa.String(3000), server_default='', nullable=False),
        sa.Column('creado_en', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('revisado_en', sa.DateTime(timezone=True), nullable=True),
        sa.Column('version', sa.Integer(), server_default='1', nullable=False),
        sa.Column('historial', sa.JSON(), server_default='[]', nullable=False),
        sa.Column('id', sa.UUID(), nullable=False),
        sa.CheckConstraint("estado IN ('pendiente','aprobada','rechazada','correccion_solicitada')", name='ck_evidencia_tarea_estado'),
        sa.CheckConstraint("documento_id IS NOT NULL OR length(btrim(enlace)) > 0 OR length(btrim(nota)) > 0", name='ck_evidencia_tarea_contenido'),
        sa.ForeignKeyConstraint(['tarea_id'], ['tareas_incubadora.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['documento_id'], ['documentos.id']),
        sa.ForeignKeyConstraint(['enviado_por'], ['usuarios.id']),
        sa.ForeignKeyConstraint(['revisado_por'], ['usuarios.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_evidencias_tareas_incubadora_tarea_id', 'evidencias_tareas_incubadora', ['tarea_id'])

    op.create_table(
        'notificaciones_incubadora',
        sa.Column('usuario_id', sa.UUID(), nullable=False),
        sa.Column('proyecto_id', sa.UUID(), nullable=False),
        sa.Column('tipo', sa.String(40), nullable=False),
        sa.Column('mensaje', sa.String(1000), nullable=False),
        sa.Column('clave_deduplicacion', sa.String(180), nullable=False),
        sa.Column('creada_en', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('leida_en', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['proyecto_id'], ['proyectos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('usuario_id', 'clave_deduplicacion', name='uq_notificacion_incubadora_dedup'),
    )
    op.create_index('ix_notificaciones_incubadora_usuario_id', 'notificaciones_incubadora', ['usuario_id'])
    op.create_index('ix_notificaciones_incubadora_proyecto_id', 'notificaciones_incubadora', ['proyecto_id'])


def downgrade() -> None:
    bind = op.get_bind()
    protected_tables = (
        'calculos_economicos_incubadora', 'clasificaciones_incubadora',
        'pasos_ruta_incubadora', 'tareas_incubadora',
        'evidencias_tareas_incubadora', 'notificaciones_incubadora',
    )
    for table in protected_tables:
        if bind.scalar(sa.text(f'SELECT EXISTS (SELECT 1 FROM {table})')):
            raise RuntimeError(f'No se puede revertir la ruta emprendedora mientras {table} conserve datos.')
    if bind.scalar(sa.text(
        "SELECT EXISTS (SELECT 1 FROM ruta_pasos_catalogo WHERE version <> 1 OR historial::jsonb <> '[]'::jsonb)"
    )):
        raise RuntimeError('No se puede revertir mientras el catálogo de rutas tenga cambios institucionales.')
    if bind.scalar(sa.text("SELECT EXISTS (SELECT 1 FROM canalizaciones_incubadora WHERE informacion_requerida <> '' OR resultado_esperado <> '' OR tipo_necesidad <> '' OR fecha_objetivo IS NOT NULL OR estado <> CASE WHEN length(btrim(resultado)) > 0 THEN 'cerrada' ELSE 'abierta' END OR motivo_cancelacion <> '' OR siguiente_accion <> '' OR cerrada_por IS NOT NULL)")):
        raise RuntimeError('No se puede revertir mientras existan datos nuevos de canalización.')
    if bind.scalar(sa.text("SELECT EXISTS (SELECT 1 FROM atenciones_incubadora WHERE evidencia_esperada <> '')")):
        raise RuntimeError('No se puede revertir mientras existan evidencias esperadas en atenciones.')
    if bind.scalar(sa.text("SELECT EXISTS (SELECT 1 FROM configuracion_incubadora WHERE umbral_margen <> 10 OR recuperacion_meses_max <> 36)")):
        raise RuntimeError('No se puede revertir mientras la calculadora tenga umbrales configurados.')

    op.drop_index('ix_notificaciones_incubadora_proyecto_id', table_name='notificaciones_incubadora')
    op.drop_index('ix_notificaciones_incubadora_usuario_id', table_name='notificaciones_incubadora')
    op.drop_table('notificaciones_incubadora')
    op.drop_index('ix_evidencias_tareas_incubadora_tarea_id', table_name='evidencias_tareas_incubadora')
    op.drop_table('evidencias_tareas_incubadora')
    op.drop_index('ix_tareas_incubadora_fecha_objetivo', table_name='tareas_incubadora')
    op.drop_index('ix_tareas_incubadora_responsable_id', table_name='tareas_incubadora')
    op.drop_index('ix_tareas_incubadora_atencion_id', table_name='tareas_incubadora')
    op.drop_index('ix_tareas_incubadora_proyecto_id', table_name='tareas_incubadora')
    op.drop_table('tareas_incubadora')
    op.drop_table('pasos_ruta_incubadora')
    op.drop_index('ix_ruta_pasos_catalogo_ruta', table_name='ruta_pasos_catalogo')
    op.drop_table('ruta_pasos_catalogo')
    op.drop_table('clasificaciones_incubadora')
    op.drop_index('ix_calculos_economicos_incubadora_proyecto_id', table_name='calculos_economicos_incubadora')
    op.drop_table('calculos_economicos_incubadora')
    op.drop_constraint('ck_canalizacion_motivo_cancelacion', 'canalizaciones_incubadora', type_='check')
    op.drop_constraint('ck_canalizacion_resultado_cierre', 'canalizaciones_incubadora', type_='check')
    op.drop_constraint('ck_canalizacion_estado', 'canalizaciones_incubadora', type_='check')
    op.drop_constraint('fk_canalizacion_cerrada_por_usuario', 'canalizaciones_incubadora', type_='foreignkey')
    for column in ('cerrada_por', 'cerrada_en', 'siguiente_accion', 'motivo_cancelacion', 'estado', 'fecha_objetivo', 'tipo_necesidad', 'resultado_esperado', 'informacion_requerida'):
        op.drop_column('canalizaciones_incubadora', column)
    op.drop_column('atenciones_incubadora', 'evidencia_esperada')
    op.drop_constraint('ck_inc_recuperacion_meses', 'configuracion_incubadora', type_='check')
    op.drop_constraint('ck_inc_umbral_margen', 'configuracion_incubadora', type_='check')
    op.drop_column('configuracion_incubadora', 'recuperacion_meses_max')
    op.drop_column('configuracion_incubadora', 'umbral_margen')
    op.drop_constraint('ck_expediente_etapa', 'expedientes_incubadora', type_='check')
    op.drop_column('expedientes_incubadora', 'etapa_previa')
    op.drop_column('expedientes_incubadora', 'etapa')
