"""Additive institutional follow-up, referencing the existing project/registration."""
from sqlalchemy import Column, String, Integer, Date, DateTime, ForeignKey, JSON, Boolean, CheckConstraint, UniqueConstraint, Numeric, func
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base
from app.models.portal import Identified


class ConfiguracionIncubadora(Base):
    __tablename__ = 'configuracion_incubadora'
    __table_args__ = (
        CheckConstraint('id = 1', name='ck_inc_config_singleton'),
        CheckConstraint('dias_inactividad IS NULL OR dias_inactividad BETWEEN 1 AND 3650', name='ck_inc_inactividad'),
        CheckConstraint('umbral_margen BETWEEN 0 AND 100', name='ck_inc_umbral_margen'),
        CheckConstraint('recuperacion_meses_max BETWEEN 1 AND 600', name='ck_inc_recuperacion_meses'),
    )
    id = Column(Integer, primary_key=True, default=1)
    dias_inactividad = Column(Integer)
    aviso_privacidad = Column(String(20000), nullable=False, default='', server_default='')
    aviso_aprobado = Column(Boolean, nullable=False, default=False, server_default='false')
    umbral_margen = Column(Numeric(5, 2), nullable=False, default=10, server_default='10')
    recuperacion_meses_max = Column(Integer, nullable=False, default=36, server_default='36')
    version = Column(Integer, nullable=False, default=1, server_default='1')
    historial = Column(JSON, nullable=False, default=list, server_default='[]')


class ServicioCatalogo(Identified, Base):
    __tablename__ = 'servicios_catalogo'
    __table_args__ = (CheckConstraint('etapa BETWEEN 1 AND 4', name='ck_servicio_etapa'), CheckConstraint('nivel BETWEEN 1 AND 3', name='ck_servicio_nivel'), CheckConstraint('orden BETWEEN 0 AND 10000', name='ck_servicio_orden'),)
    nombre = Column(String(160), nullable=False)
    etapa = Column(Integer, nullable=False, index=True)
    nivel = Column(Integer, nullable=False)
    objetivo = Column(String(3000), nullable=False)
    resultado_esperado = Column(String(3000), nullable=False)
    canalizacion = Column(String(3000), nullable=False, default='', server_default='')
    orden = Column(Integer, nullable=False, default=0, server_default='0')
    activo = Column(Boolean, nullable=False, default=True, server_default='true')
    version = Column(Integer, nullable=False, default=1, server_default='1')
    historial = Column(JSON, nullable=False, default=list, server_default='[]')


class HitoCatalogo(Identified, Base):
    __tablename__ = 'hitos_catalogo'
    __table_args__ = (CheckConstraint('orden BETWEEN 0 AND 10000', name='ck_hito_orden'),)
    servicio_id = Column(UUID(as_uuid=True), ForeignKey('servicios_catalogo.id'), nullable=False, index=True)
    nombre = Column(String(160), nullable=False)
    orden = Column(Integer, nullable=False, default=0, server_default='0')
    activo = Column(Boolean, nullable=False, default=True, server_default='true')
    propuesta = Column(Boolean, nullable=False, default=True, server_default='true')
    version = Column(Integer, nullable=False, default=1, server_default='1')
    historial = Column(JSON, nullable=False, default=list, server_default='[]')


class DiagnosticoIncubadora(Identified, Base):
    __tablename__ = 'diagnosticos_incubadora'
    __table_args__ = (CheckConstraint('proyecto_id IS NOT NULL OR registro_id IS NOT NULL', name='ck_diagnostico_origen'),)
    proyecto_id = Column(UUID(as_uuid=True), ForeignKey('proyectos.id'), unique=True)
    registro_id = Column(UUID(as_uuid=True), ForeignKey('registros_iniciales.id'), unique=True)
    usuario_id = Column(UUID(as_uuid=True), ForeignKey('usuarios.id'), nullable=False, index=True)
    datos = Column(JSON, nullable=False)
    consentimiento = Column(JSON, nullable=False)
    version = Column(Integer, nullable=False, default=1, server_default='1')
    historial = Column(JSON, nullable=False, default=list, server_default='[]')
    creado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ExpedienteIncubadora(Identified, Base):
    __tablename__ = 'expedientes_incubadora'
    __table_args__ = (
        CheckConstraint("estado IN ('activo','en_seguimiento','pausado','concluido','formalizado')", name='ck_expediente_estado'),
        CheckConstraint("estado NOT IN ('pausado','concluido','formalizado') OR (length(btrim(motivo)) > 0 AND fecha_estado IS NOT NULL)", name='ck_expediente_cierre'),
        CheckConstraint("etapa IN ('registrado','diagnostico','revision_economica','en_desarrollo','en_validacion','en_validacion_tecnologica','en_formalizacion','en_operacion','canalizado','pausado','abandonado','concluido')", name='ck_expediente_etapa'),
    )
    proyecto_id = Column(UUID(as_uuid=True), ForeignKey('proyectos.id'), nullable=False, unique=True)
    asesor_id = Column(UUID(as_uuid=True), ForeignKey('usuarios.id'), index=True)
    primer_contacto = Column(Date)
    estado = Column(String(30), nullable=False, default='activo', server_default='activo')
    etapa = Column(String(40), nullable=False, default='registrado', server_default='registrado')
    etapa_previa = Column(String(40))
    motivo = Column(String(3000), nullable=False, default='', server_default='')
    fecha_estado = Column(Date)
    proxima_revision = Column(Date, index=True)
    ultimo_movimiento = Column(Date, nullable=False)
    version = Column(Integer, nullable=False, default=1, server_default='1')
    historial = Column(JSON, nullable=False, default=list, server_default='[]')


class AtencionIncubadora(Identified, Base):
    __tablename__ = 'atenciones_incubadora'
    __table_args__ = (CheckConstraint("tipo IN ('diagnostico','asesoria','seguimiento','canalizacion','cierre','recuperacion')", name='ck_atencion_tipo'), CheckConstraint('length(btrim(actividad)) BETWEEN 1 AND 3000', name='ck_atencion_actividad'), CheckConstraint('fecha_revision >= fecha', name='ck_atencion_revision'),)
    proyecto_id = Column(UUID(as_uuid=True), ForeignKey('proyectos.id'), nullable=False, index=True)
    fecha = Column(Date, nullable=False)
    tipo = Column(String(30), nullable=False)
    servicio_id = Column(UUID(as_uuid=True), ForeignKey('servicios_catalogo.id'), index=True)
    actividad = Column(String(3000), nullable=False)
    responsable_id = Column(UUID(as_uuid=True), ForeignKey('usuarios.id'), nullable=False, index=True)
    fecha_revision = Column(Date, nullable=False, index=True)
    evidencia_esperada = Column(String(1000), nullable=False, default='', server_default='')
    documento_id = Column(UUID(as_uuid=True), ForeignKey('documentos.id'))
    evidencia_url = Column(String(2000), nullable=False, default='', server_default='')
    resultado = Column(String(3000), nullable=False, default='', server_default='')
    siguiente_accion = Column(String(3000), nullable=False, default='', server_default='')
    registrado_por = Column(UUID(as_uuid=True), ForeignKey('usuarios.id'), nullable=False)
    creado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ProyectoHito(Base):
    __tablename__ = 'proyecto_hitos'
    __table_args__ = (CheckConstraint("estado IN ('pendiente','en_curso','cumplido')", name='ck_proyecto_hito_estado'), CheckConstraint("estado != 'cumplido' OR fecha IS NOT NULL", name='ck_proyecto_hito_fecha'),)
    proyecto_id = Column(UUID(as_uuid=True), ForeignKey('proyectos.id'), primary_key=True)
    hito_id = Column(UUID(as_uuid=True), ForeignKey('hitos_catalogo.id'), primary_key=True)
    estado = Column(String(20), nullable=False)
    fecha = Column(Date)
    documento_id = Column(UUID(as_uuid=True), ForeignKey('documentos.id'))
    evidencia_url = Column(String(2000), nullable=False, default='', server_default='')
    version = Column(Integer, nullable=False, default=1, server_default='1')
    historial = Column(JSON, nullable=False, default=list, server_default='[]')


class CanalizacionIncubadora(Identified, Base):
    __tablename__ = 'canalizaciones_incubadora'
    __table_args__ = (
        CheckConstraint("estado IN ('abierta','cerrada','cancelada')", name='ck_canalizacion_estado'),
        CheckConstraint("estado != 'cerrada' OR length(btrim(resultado)) > 0", name='ck_canalizacion_resultado_cierre'),
        CheckConstraint("estado != 'cancelada' OR length(btrim(motivo_cancelacion)) > 0", name='ck_canalizacion_motivo_cancelacion'),
    )
    proyecto_id = Column(UUID(as_uuid=True), ForeignKey('proyectos.id'), nullable=False, index=True)
    atencion_id = Column(UUID(as_uuid=True), ForeignKey('atenciones_incubadora.id'), nullable=False, unique=True)
    destino = Column(String(300), nullable=False)
    motivo = Column(String(3000), nullable=False)
    tipo_necesidad = Column(String(120), nullable=False, default='', server_default='')
    fecha = Column(Date, nullable=False)
    documento_id = Column(UUID(as_uuid=True), ForeignKey('documentos.id'))
    evidencia_url = Column(String(2000), nullable=False, default='', server_default='')
    resultado = Column(String(3000), nullable=False, default='', server_default='')
    informacion_requerida = Column(String(3000), nullable=False, default='', server_default='')
    resultado_esperado = Column(String(3000), nullable=False, default='', server_default='')
    fecha_objetivo = Column(Date)
    estado = Column(String(20), nullable=False, default='abierta', server_default='abierta')
    motivo_cancelacion = Column(String(3000), nullable=False, default='', server_default='')
    siguiente_accion = Column(String(3000), nullable=False, default='', server_default='')
    cerrada_en = Column(DateTime(timezone=True))
    cerrada_por = Column(UUID(as_uuid=True), ForeignKey('usuarios.id'))
    version = Column(Integer, nullable=False, default=1, server_default='1')
    historial = Column(JSON, nullable=False, default=list, server_default='[]')


class CalculoEconomicoIncubadora(Identified, Base):
    __tablename__ = 'calculos_economicos_incubadora'
    __table_args__ = (
        UniqueConstraint('proyecto_id', 'version', name='uq_calculo_proyecto_version'),
        CheckConstraint('version >= 1', name='ck_calculo_version'),
        CheckConstraint("semaforo IN ('rojo','amarillo','verde')", name='ck_calculo_semaforo'),
        CheckConstraint('inversion_inicial >= 0 AND costos_fijos >= 0 AND costo_variable_unitario >= 0 AND precio_venta > 0 AND unidades_estimadas >= 0', name='ck_calculo_entradas'),
    )
    proyecto_id = Column(UUID(as_uuid=True), ForeignKey('proyectos.id', ondelete='CASCADE'), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    inversion_inicial = Column(Numeric(14, 2), nullable=False)
    costos_fijos = Column(Numeric(14, 2), nullable=False)
    costo_variable_unitario = Column(Numeric(14, 2), nullable=False)
    precio_venta = Column(Numeric(14, 2), nullable=False)
    unidades_estimadas = Column(Integer, nullable=False)
    observaciones = Column(String(500), nullable=False, default='', server_default='')
    ingreso_mensual = Column(Numeric(14, 2), nullable=False)
    costo_variable_mensual = Column(Numeric(14, 2), nullable=False)
    costo_total_mensual = Column(Numeric(14, 2), nullable=False)
    utilidad_mensual = Column(Numeric(14, 2), nullable=False)
    contribucion_unitaria = Column(Numeric(14, 2), nullable=False)
    punto_equilibrio_unidades = Column(Numeric(14, 3))
    margen_porcentaje = Column(Numeric(8, 3))
    meses_recuperacion = Column(Numeric(12, 2))
    semaforo = Column(String(12), nullable=False)
    creado_por = Column(UUID(as_uuid=True), ForeignKey('usuarios.id'), nullable=False)
    creado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ClasificacionIncubadora(Identified, Base):
    __tablename__ = 'clasificaciones_incubadora'
    __table_args__ = (
        UniqueConstraint('proyecto_id', name='uq_clasificacion_proyecto'),
        CheckConstraint("tipo_solicitado IN ('normal','base_tecnologica','no_seguro')", name='ck_clasificacion_solicitado'),
        CheckConstraint("tipo_sugerido IS NULL OR tipo_sugerido IN ('normal','base_tecnologica')", name='ck_clasificacion_sugerido'),
        CheckConstraint("tipo_confirmado IS NULL OR tipo_confirmado IN ('normal','base_tecnologica')", name='ck_clasificacion_confirmado'),
    )
    proyecto_id = Column(UUID(as_uuid=True), ForeignKey('proyectos.id', ondelete='CASCADE'), nullable=False)
    tipo_solicitado = Column(String(30), nullable=False)
    respuesta_tecnologia = Column(Boolean)
    respuesta_prototipo = Column(Boolean)
    respuesta_propiedad_intelectual = Column(Boolean)
    tipo_sugerido = Column(String(30))
    tipo_confirmado = Column(String(30))
    motivo_cambio = Column(String(3000), nullable=False, default='', server_default='')
    revisado_por = Column(UUID(as_uuid=True), ForeignKey('usuarios.id'))
    revisado_en = Column(DateTime(timezone=True))
    version = Column(Integer, nullable=False, default=1, server_default='1')
    historial = Column(JSON, nullable=False, default=list, server_default='[]')
    actualizado_por = Column(UUID(as_uuid=True), ForeignKey('usuarios.id'), nullable=False)
    actualizado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class RutaPasoCatalogo(Base):
    __tablename__ = 'ruta_pasos_catalogo'
    __table_args__ = (
        CheckConstraint("ruta IN ('normal','tecnologica','comun')", name='ck_ruta_catalogo_ruta'),
        CheckConstraint('orden BETWEEN 1 AND 1000', name='ck_ruta_catalogo_orden'),
    )
    clave = Column(String(12), primary_key=True)
    ruta = Column(String(20), nullable=False, index=True)
    titulo = Column(String(180), nullable=False)
    contenido = Column(String(3000), nullable=False)
    criterio_salida = Column(String(3000), nullable=False)
    orden = Column(Integer, nullable=False)
    obligatorio = Column(Boolean, nullable=False, default=True, server_default='true')
    activo = Column(Boolean, nullable=False, default=True, server_default='true')
    version = Column(Integer, nullable=False, default=1, server_default='1')
    historial = Column(JSON, nullable=False, default=list, server_default='[]')


class PasoRutaIncubadora(Base):
    __tablename__ = 'pasos_ruta_incubadora'
    __table_args__ = (
        CheckConstraint("estado IN ('pendiente','en_curso','en_revision','completado','no_aplica','requiere_correccion')", name='ck_paso_ruta_estado'),
        CheckConstraint("estado != 'no_aplica' OR length(btrim(justificacion)) > 0", name='ck_paso_ruta_no_aplica'),
    )
    proyecto_id = Column(UUID(as_uuid=True), ForeignKey('proyectos.id', ondelete='CASCADE'), primary_key=True)
    paso_clave = Column(String(12), ForeignKey('ruta_pasos_catalogo.clave'), primary_key=True)
    estado = Column(String(24), nullable=False, default='pendiente', server_default='pendiente')
    justificacion = Column(String(3000), nullable=False, default='', server_default='')
    documento_id = Column(UUID(as_uuid=True), ForeignKey('documentos.id'))
    evidencia_url = Column(String(2000), nullable=False, default='', server_default='')
    evidencia_texto = Column(String(3000), nullable=False, default='', server_default='')
    observacion_revision = Column(String(3000), nullable=False, default='', server_default='')
    actualizado_por = Column(UUID(as_uuid=True), ForeignKey('usuarios.id'), nullable=False)
    actualizado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    version = Column(Integer, nullable=False, default=1, server_default='1')
    historial = Column(JSON, nullable=False, default=list, server_default='[]')


class TareaIncubadora(Identified, Base):
    __tablename__ = 'tareas_incubadora'
    __table_args__ = (
        CheckConstraint("estado IN ('pendiente','en_proceso','completada','cancelada')", name='ck_tarea_incubadora_estado'),
        CheckConstraint('length(btrim(titulo)) BETWEEN 1 AND 180', name='ck_tarea_incubadora_titulo'),
        CheckConstraint('length(btrim(evidencia_esperada)) BETWEEN 1 AND 1000', name='ck_tarea_incubadora_evidencia'),
        CheckConstraint("estado != 'cancelada' OR length(btrim(motivo_cancelacion)) > 0", name='ck_tarea_incubadora_cancelacion'),
    )
    proyecto_id = Column(UUID(as_uuid=True), ForeignKey('proyectos.id', ondelete='CASCADE'), nullable=False, index=True)
    atencion_id = Column(UUID(as_uuid=True), ForeignKey('atenciones_incubadora.id', ondelete='SET NULL'), index=True)
    titulo = Column(String(180), nullable=False)
    descripcion = Column(String(3000), nullable=False, default='', server_default='')
    responsable_id = Column(UUID(as_uuid=True), ForeignKey('usuarios.id'), nullable=False, index=True)
    fecha_objetivo = Column(Date, nullable=False, index=True)
    evidencia_esperada = Column(String(1000), nullable=False)
    obligatoria = Column(Boolean, nullable=False, default=True, server_default='true')
    estado = Column(String(20), nullable=False, default='pendiente', server_default='pendiente')
    motivo_cancelacion = Column(String(3000), nullable=False, default='', server_default='')
    creado_por = Column(UUID(as_uuid=True), ForeignKey('usuarios.id'), nullable=False)
    creado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    actualizado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    version = Column(Integer, nullable=False, default=1, server_default='1')
    historial = Column(JSON, nullable=False, default=list, server_default='[]')


class EvidenciaTareaIncubadora(Identified, Base):
    __tablename__ = 'evidencias_tareas_incubadora'
    __table_args__ = (
        CheckConstraint("estado IN ('pendiente','aprobada','rechazada','correccion_solicitada')", name='ck_evidencia_tarea_estado'),
        CheckConstraint(
            "documento_id IS NOT NULL OR length(btrim(enlace)) > 0 OR length(btrim(nota)) > 0",
            name='ck_evidencia_tarea_contenido',
        ),
    )
    tarea_id = Column(UUID(as_uuid=True), ForeignKey('tareas_incubadora.id', ondelete='CASCADE'), nullable=False, index=True)
    documento_id = Column(UUID(as_uuid=True), ForeignKey('documentos.id'))
    enlace = Column(String(2000), nullable=False, default='', server_default='')
    nota = Column(String(3000), nullable=False, default='', server_default='')
    estado = Column(String(24), nullable=False, default='pendiente', server_default='pendiente')
    enviado_por = Column(UUID(as_uuid=True), ForeignKey('usuarios.id'), nullable=False)
    revisado_por = Column(UUID(as_uuid=True), ForeignKey('usuarios.id'))
    comentario_revision = Column(String(3000), nullable=False, default='', server_default='')
    creado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    revisado_en = Column(DateTime(timezone=True))
    version = Column(Integer, nullable=False, default=1, server_default='1')
    historial = Column(JSON, nullable=False, default=list, server_default='[]')


class NotificacionIncubadora(Identified, Base):
    __tablename__ = 'notificaciones_incubadora'
    __table_args__ = (UniqueConstraint('usuario_id', 'clave_deduplicacion', name='uq_notificacion_incubadora_dedup'),)
    usuario_id = Column(UUID(as_uuid=True), ForeignKey('usuarios.id', ondelete='CASCADE'), nullable=False, index=True)
    proyecto_id = Column(UUID(as_uuid=True), ForeignKey('proyectos.id', ondelete='CASCADE'), nullable=False, index=True)
    tipo = Column(String(40), nullable=False)
    mensaje = Column(String(1000), nullable=False)
    clave_deduplicacion = Column(String(180), nullable=False)
    creada_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    leida_en = Column(DateTime(timezone=True))
