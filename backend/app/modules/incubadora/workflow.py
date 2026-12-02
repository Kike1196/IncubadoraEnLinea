from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import case, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.access import advisor_project, assigned, profile
from app.auth.security import get_current_user
from app.database import get_db
from app.models import (
    AtencionIncubadora,
    CalculoEconomicoIncubadora,
    CanalizacionIncubadora,
    ClasificacionIncubadora,
    ConfiguracionIncubadora,
    Documento,
    EvidenciaTareaIncubadora,
    ExpedienteIncubadora,
    NotificacionIncubadora,
    PasoRutaIncubadora,
    Proyecto,
    RolUsuario,
    RutaPasoCatalogo,
    TareaIncubadora,
    Usuario,
)
from app.modules.compartido.services import admin, fail, project_access, record, serialized, today
from app.modules.incubadora.services import diagnostic_for, expediente, inactive
from app.modules.incubadora.services import responsible
from app.modules.innovacion.services import audit, check_version
from app.schemas.incubation_workflow import (
    CalculatorInput,
    ClassificationInput,
    ClassificationReviewInput,
    EvidenceReviewInput,
    NotificationReadInput,
    ProjectStageInput,
    ReferralWorkflowInput,
    RouteCatalogInput,
    RouteStepInput,
    TaskEvidenceInput,
    TaskInput,
    TaskUpdateInput,
)

router = APIRouter(prefix='/portal/incubadora', tags=['Ruta emprendedora'])

MONEY = Decimal('0.01')
UNITS = Decimal('0.001')
PERCENT = Decimal('0.001')
STAGE_TRANSITIONS = {
    'registrado': {'diagnostico'},
    'diagnostico': {'revision_economica', 'en_desarrollo'},
    'revision_economica': {'en_desarrollo', 'en_validacion', 'en_validacion_tecnologica'},
    'en_desarrollo': {'en_validacion', 'en_validacion_tecnologica', 'en_formalizacion'},
    'en_validacion': {'en_desarrollo', 'en_formalizacion', 'en_operacion'},
    'en_validacion_tecnologica': {'en_desarrollo', 'en_formalizacion', 'en_operacion'},
    'en_formalizacion': {'en_operacion', 'en_validacion', 'en_validacion_tecnologica'},
    'en_operacion': {'concluido', 'abandonado'},
    'canalizado': {'diagnostico', 'revision_economica', 'en_desarrollo', 'en_validacion', 'en_validacion_tecnologica', 'en_formalizacion', 'en_operacion'},
    'pausado': {'diagnostico', 'revision_economica', 'en_desarrollo', 'en_validacion', 'en_validacion_tecnologica', 'en_formalizacion', 'en_operacion'},
    'abandonado': set(),
    'concluido': set(),
}


def _manage_project(db, user, key):
    if admin(user):
        return project_access(db, user, key)
    if profile(db, user) == 'asesor':
        return advisor_project(db, user, key)
    fail('Esta acción requiere coordinación o el asesor asignado.', 403)


def _visible_project(db, user, key):
    if admin(user):
        return project_access(db, user, key)
    if profile(db, user) == 'asesor' and assigned(db, user, key):
        return advisor_project(db, user, key)
    return project_access(db, user, key)


def _ensure_folder(db, project, user):
    return expediente(db, project, user, True)


def _round(value, precision=MONEY):
    return value.quantize(precision, rounding=ROUND_HALF_UP)


def _calculation(values, settings):
    investment = values.inversion_inicial
    fixed = values.costos_fijos
    variable = values.costo_variable_unitario
    price = values.precio_venta
    units = Decimal(values.unidades_estimadas)
    revenue = price * units
    variable_cost = variable * units
    total_cost = fixed + variable_cost
    profit = revenue - total_cost
    contribution = price - variable
    break_even = fixed / contribution if contribution > 0 else None
    margin = profit / revenue * Decimal(100) if revenue > 0 else None
    recovery = investment / profit if profit > 0 else None
    if contribution <= 0 or profit <= 0 or break_even is None or units < break_even:
        signal = 'rojo'
    elif margin < Decimal(str(settings.umbral_margen)) or (
        recovery is not None and recovery > settings.recuperacion_meses_max
    ):
        signal = 'amarillo'
    else:
        signal = 'verde'
    return {
        'ingreso_mensual': _round(revenue),
        'costo_variable_mensual': _round(variable_cost),
        'costo_total_mensual': _round(total_cost),
        'utilidad_mensual': _round(profit),
        'contribucion_unitaria': _round(contribution),
        'punto_equilibrio_unidades': _round(break_even, UNITS) if break_even is not None else None,
        'margen_porcentaje': _round(margin, PERCENT) if margin is not None else None,
        'meses_recuperacion': _round(recovery) if recovery is not None else None,
        'semaforo': signal,
    }


def _classification_suggestion(payload):
    answers = (
        payload.respuesta_tecnologia,
        payload.respuesta_prototipo,
        payload.respuesta_propiedad_intelectual,
    )
    if all(answer is not None for answer in answers):
        return 'base_tecnologica' if sum(answers) >= 2 else 'normal'
    return payload.tipo_solicitado if payload.tipo_solicitado != 'no_seguro' else None


def _classification_view(row):
    if row is None:
        return None
    return {
        **serialized(row),
        'confirmada': row.tipo_confirmado is not None,
        'pendiente_revision': row.tipo_confirmado is None,
    }


def _notification(db, user_id, project_id, kind, message, deduplication_key):
    db.execute(
        pg_insert(NotificacionIncubadora)
        .values(
            id=uuid4(),
            usuario_id=user_id,
            proyecto_id=project_id,
            tipo=kind,
            mensaje=message[:1000],
            clave_deduplicacion=deduplication_key,
        )
        .on_conflict_do_nothing(
            index_elements=['usuario_id', 'clave_deduplicacion'],
        )
    )


def _project_recipients(db, project):
    recipients = {project.usuario_id}
    folder = db.scalar(
        select(ExpedienteIncubadora).where(ExpedienteIncubadora.proyecto_id == project.id)
    )
    if folder and folder.asesor_id:
        recipients.add(folder.asesor_id)
    return recipients


def _notify_project(db, project, kind, message, deduplication_key):
    for recipient in _project_recipients(db, project):
        _notification(db, recipient, project.id, kind, message, deduplication_key)


def _notify_managers(db, project, kind, message, deduplication_key):
    recipients = set(
        db.scalars(select(Usuario.id).where(Usuario.rol == RolUsuario.admin)).all()
    )
    folder = db.scalar(
        select(ExpedienteIncubadora).where(ExpedienteIncubadora.proyecto_id == project.id)
    )
    if folder and folder.asesor_id:
        recipients.add(folder.asesor_id)
    for recipient in recipients:
        _notification(db, recipient, project.id, kind, message, deduplication_key)


def _route_for(classification):
    if not classification or not classification.tipo_confirmado:
        return None
    return 'tecnologica' if classification.tipo_confirmado == 'base_tecnologica' else 'normal'


def _ensure_route_rows(db, project, user):
    classification = db.scalar(
        select(ClasificacionIncubadora).where(ClasificacionIncubadora.proyecto_id == project.id)
    )
    route = _route_for(classification)
    if route is None:
        return [], classification, False
    steps = db.scalars(
        select(RutaPasoCatalogo)
        .where(
            RutaPasoCatalogo.activo.is_(True),
            RutaPasoCatalogo.ruta.in_((route, 'comun')),
        )
        .order_by(case((RutaPasoCatalogo.ruta == 'comun', 1), else_=0), RutaPasoCatalogo.orden)
    ).all()
    existing = {
        row.paso_clave
        for row in db.scalars(
            select(PasoRutaIncubadora).where(PasoRutaIncubadora.proyecto_id == project.id)
        )
    }
    created = False
    for step in steps:
        if step.clave not in existing:
            db.add(
                PasoRutaIncubadora(
                    proyecto_id=project.id,
                    paso_clave=step.clave,
                    actualizado_por=project.usuario_id,
                    version=0,
                    historial=[],
                )
            )
            created = True
    if created:
        db.flush()
    rows = db.execute(
        select(PasoRutaIncubadora, RutaPasoCatalogo)
        .join(RutaPasoCatalogo, RutaPasoCatalogo.clave == PasoRutaIncubadora.paso_clave)
        .where(
            PasoRutaIncubadora.proyecto_id == project.id,
            or_(RutaPasoCatalogo.ruta.in_((route, 'comun')), PasoRutaIncubadora.estado != 'pendiente'),
        )
        .order_by(case((RutaPasoCatalogo.ruta == 'comun', 1), else_=0), RutaPasoCatalogo.orden)
    ).all()
    return rows, classification, created


@router.get('/proyectos/{key}/calculadora')
def calculation_history(key: UUID, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    project = _visible_project(db, user, key)
    settings = db.get(ConfiguracionIncubadora, 1)
    versions = db.scalars(
        select(CalculoEconomicoIncubadora)
        .where(CalculoEconomicoIncubadora.proyecto_id == project.id)
        .order_by(CalculoEconomicoIncubadora.version)
    ).all()
    return {
        'umbral_margen': float(settings.umbral_margen) if settings else 10,
        'recuperacion_meses_max': settings.recuperacion_meses_max if settings else 36,
        'version_actual': versions[-1].version if versions else 0,
        'historial': [serialized(row) for row in versions],
    }


@router.post('/proyectos/{key}/calculadora', status_code=201)
def save_calculation(key: UUID, payload: CalculatorInput, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    project = project_access(db, user, key, owner_only=True)
    if project.usuario_id != user.id:
        fail('Solo el titular puede capturar los supuestos económicos.', 403)
    record(db, Proyecto, key, lock=True)
    settings = db.get(ConfiguracionIncubadora, 1)
    if settings is None:
        settings = ConfiguracionIncubadora(id=1, historial=[])
        db.add(settings)
        db.flush()
    latest = db.scalar(
        select(func.max(CalculoEconomicoIncubadora.version))
        .where(CalculoEconomicoIncubadora.proyecto_id == key)
    ) or 0
    if payload.version != latest:
        fail('La calculadora cambió. Actualiza el expediente antes de recalcular.', 409)
    row = CalculoEconomicoIncubadora(
        id=uuid4(),
        proyecto_id=key,
        version=latest + 1,
        creado_por=user.id,
        **payload.model_dump(exclude={'version'}),
        **_calculation(payload, settings),
    )
    db.add(row)
    folder = _ensure_folder(db, project, user)
    folder.ultimo_movimiento = today()
    if folder.etapa == 'registrado':
        folder.etapa = 'revision_economica'
    audit(folder, user, 'calculadora', version=row.version, semaforo=row.semaforo)
    db.commit()
    return serialized(row)


@router.put('/proyectos/{key}/clasificacion')
def save_classification(key: UUID, payload: ClassificationInput, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    project = project_access(db, user, key, owner_only=True)
    if project.usuario_id != user.id:
        fail('Solo el titular puede proponer una clasificación.', 403)
    if not db.scalar(
        select(CalculoEconomicoIncubadora.id)
        .where(CalculoEconomicoIncubadora.proyecto_id == key)
        .limit(1)
    ):
        fail('Completa primero la calculadora económica.', 409)
    record(db, Proyecto, key, lock=True)
    row = db.scalar(
        select(ClasificacionIncubadora)
        .where(ClasificacionIncubadora.proyecto_id == key)
        .with_for_update()
    )
    if row:
        check_version(row, payload.version)
    elif payload.version:
        fail('La clasificación aún no existe.', 404)
    else:
        row = ClasificacionIncubadora(
            id=uuid4(), proyecto_id=key, actualizado_por=user.id, version=0, historial=[]
        )
        db.add(row)
    old_confirmed = row.tipo_confirmado
    for name, value in payload.model_dump(exclude={'version'}).items():
        setattr(row, name, value)
    row.tipo_sugerido = _classification_suggestion(payload)
    if old_confirmed and old_confirmed != row.tipo_sugerido:
        row.tipo_confirmado = None
        row.revisado_por = None
        row.revisado_en = None
    row.actualizado_por = user.id
    audit(row, user, 'propuesta_clasificacion', tipo_sugerido=row.tipo_sugerido)
    if row.tipo_confirmado is None:
        _notify_managers(
            db, project, 'clasificacion_pendiente',
            'Hay una clasificación de proyecto pendiente de revisión.',
            f'clasificacion-pendiente:{row.id}:{row.version + 1}',
        )
    db.commit()
    return _classification_view(row)


@router.get('/proyectos/{key}/clasificacion')
def get_classification(key: UUID, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    project = _visible_project(db, user, key)
    row = db.scalar(
        select(ClasificacionIncubadora).where(ClasificacionIncubadora.proyecto_id == project.id)
    )
    return _classification_view(row)


@router.put('/proyectos/{key}/clasificacion/revision')
def review_classification(key: UUID, payload: ClassificationReviewInput, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    project = _manage_project(db, user, key)
    row = db.scalar(
        select(ClasificacionIncubadora)
        .where(ClasificacionIncubadora.proyecto_id == key)
        .with_for_update()
    )
    if row is None:
        fail('El emprendedor debe proponer una clasificación antes de revisarla.', 409)
    check_version(row, payload.version)
    suggestion = row.tipo_sugerido or row.tipo_solicitado
    if payload.tipo_confirmado != suggestion and not payload.motivo_cambio.strip():
        fail('Justifica el cambio respecto de la clasificación propuesta.', 422)
    previous = row.tipo_confirmado
    row.tipo_confirmado = payload.tipo_confirmado
    row.motivo_cambio = payload.motivo_cambio.strip()
    row.revisado_por = user.id
    row.revisado_en = datetime.now(timezone.utc)
    row.actualizado_por = user.id
    audit(row, user, 'revision_clasificacion', anterior=previous, tipo=payload.tipo_confirmado, motivo=row.motivo_cambio)
    _ensure_route_rows(db, project, user)
    _notify_project(db, project, 'clasificacion_confirmada', 'La clasificación del proyecto fue confirmada por coordinación.', f'clasificacion:{row.id}:{row.version + 1}')
    db.commit()
    return _classification_view(row)


@router.get('/rutas/catalogo')
def route_catalog(db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    if not admin(user):
        fail('Esta consulta requiere coordinación.', 403)
    return [
        serialized(row)
        for row in db.scalars(select(RutaPasoCatalogo).order_by(RutaPasoCatalogo.ruta, RutaPasoCatalogo.orden))
    ]


@router.put('/rutas/catalogo/{key}')
def save_route_catalog(key: str, payload: RouteCatalogInput, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    if not admin(user):
        fail('Esta operación requiere coordinación.', 403)
    if not key or len(key) > 12 or not key.replace('_', '').isalnum():
        fail('La clave del paso no es válida.', 422)
    row = db.scalar(
        select(RutaPasoCatalogo).where(RutaPasoCatalogo.clave == key).with_for_update()
    )
    if row:
        check_version(row, payload.version)
        before = {name: getattr(row, name) for name in ('ruta', 'titulo', 'contenido', 'criterio_salida', 'orden', 'obligatorio', 'activo')}
    elif payload.version:
        fail('El paso del catálogo no existe.', 404)
    else:
        row = RutaPasoCatalogo(clave=key, version=0, historial=[])
        db.add(row)
        before = None
    for field, value in payload.model_dump(exclude={'version'}).items():
        setattr(row, field, value)
    audit(row, user, 'catalogo_ruta', anterior=before)
    db.commit()
    return serialized(row)


@router.get('/proyectos/{key}/ruta')
def project_route(key: UUID, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    project = _visible_project(db, user, key)
    rows, classification, created = _ensure_route_rows(db, project, user)
    if created:
        db.commit()
    return {
        'clasificacion': _classification_view(classification),
        'tipo_ruta': classification.tipo_confirmado if classification else None,
        'requiere_revision': bool(classification and classification.tipo_confirmado is None),
        'pasos': [
            {
                **serialized(state),
                'titulo': catalog.titulo,
                'ruta': catalog.ruta,
                'contenido': catalog.contenido,
                'criterio_salida': catalog.criterio_salida,
                'obligatorio': catalog.obligatorio,
                'activo': catalog.activo,
            }
            for state, catalog in rows
        ],
    }


@router.put('/proyectos/{key}/ruta/{step_key}')
def update_project_route_step(key: UUID, step_key: str, payload: RouteStepInput, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    project = _visible_project(db, user, key)
    manager = admin(user) or profile(db, user) == 'asesor' and assigned(db, user, key)
    owner = project.usuario_id == user.id
    if not manager and not owner:
        fail('Solo el titular o el asesor asignado puede actualizar la ruta.', 403)
    rows, classification, _ = _ensure_route_rows(db, project, user)
    if classification is None or classification.tipo_confirmado is None:
        fail('La clasificación debe ser confirmada antes de iniciar la ruta.', 409)
    state = db.scalar(
        select(PasoRutaIncubadora)
        .where(PasoRutaIncubadora.proyecto_id == key, PasoRutaIncubadora.paso_clave == step_key)
        .with_for_update()
    )
    if state is None:
        fail('El paso no pertenece a la ruta activa del proyecto.', 404)
    check_version(state, payload.version)
    if owner and not manager and payload.estado not in ('en_curso', 'en_revision'):
        fail('El titular puede avanzar o enviar evidencia a revisión; la aprobación corresponde al asesor.', 403)
    if manager and payload.estado == 'en_revision':
        fail('El asesor revisa evidencia; no la envía en nombre del titular.', 422)
    if payload.documento_id:
        document = record(db, Documento, payload.documento_id)
        if document.proyecto_id != key:
            fail('La evidencia debe pertenecer al mismo expediente.', 403)
    if payload.estado == 'completado' and not (payload.documento_id or payload.evidencia_url or payload.evidencia_texto.strip()):
        fail('Se requiere evidencia para marcar el paso como cumplido.', 422)
    if payload.estado == 'requiere_correccion' and not payload.observacion_revision.strip():
        fail('Explica qué debe corregirse en la evidencia.', 422)
    previous = state.estado
    state.estado = payload.estado
    state.documento_id = payload.documento_id
    state.evidencia_url = payload.evidencia_url
    state.evidencia_texto = payload.evidencia_texto
    state.justificacion = payload.justificacion
    state.observacion_revision = payload.observacion_revision
    state.actualizado_por = user.id
    state.actualizado_en = datetime.now(timezone.utc)
    audit(state, user, 'paso_ruta', anterior=previous, estado=state.estado)
    if payload.estado == 'en_revision':
        _notify_project(db, project, 'evidencia_ruta', 'Se envió evidencia de un paso de la ruta para revisión.', f'ruta:{key}:{step_key}:{state.version + 1}')
        _notify_managers(db, project, 'evidencia_pendiente', f'Hay evidencia pendiente para el paso {step_key}.', f'ruta-revision:{key}:{step_key}:{state.version + 1}')
    if payload.estado == 'requiere_correccion':
        _notification(db, project.usuario_id, key, 'correccion_ruta', 'La evidencia de un paso de la ruta requiere correcciones.', f'ruta-correccion:{key}:{step_key}:{state.version + 1}')
    db.commit()
    return serialized(state)


def _task_view(db, task):
    evidence = db.scalars(
        select(EvidenciaTareaIncubadora)
        .where(EvidenciaTareaIncubadora.tarea_id == task.id)
        .order_by(EvidenciaTareaIncubadora.creado_en)
    ).all()
    return {**serialized(task), 'evidencias': [serialized(item) for item in evidence]}


@router.get('/proyectos/{key}/tareas')
def list_project_tasks(key: UUID, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    project = _visible_project(db, user, key)
    tasks = db.scalars(
        select(TareaIncubadora)
        .where(TareaIncubadora.proyecto_id == project.id)
        .order_by(TareaIncubadora.fecha_objetivo, TareaIncubadora.creado_en)
    ).all()
    return [_task_view(db, task) for task in tasks]


@router.post('/proyectos/{key}/tareas/{task_id}', status_code=201)
def create_project_task(key: UUID, task_id: UUID, payload: TaskInput, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    project = _manage_project(db, user, key)
    folder = _ensure_folder(db, project, user)
    check_version(folder, payload.version)
    if payload.fecha_objetivo < today():
        fail('La fecha objetivo no puede estar vencida al asignar la tarea.', 422)
    responsible(db, project, payload.responsable_id)
    if payload.atencion_id:
        attention = record(db, AtencionIncubadora, payload.atencion_id)
        if attention.proyecto_id != project.id:
            fail('La atención debe pertenecer al mismo expediente.', 422)
    previous = db.get(TareaIncubadora, task_id)
    fields = payload.model_dump(exclude={'version'})
    if previous:
        if previous.proyecto_id != project.id or any(getattr(previous, field) != value for field, value in fields.items()):
            fail('La tarea ya existe con otros datos.', 409)
        return _task_view(db, previous)
    row = TareaIncubadora(
        id=task_id,
        proyecto_id=project.id,
        creado_por=user.id,
        version=0,
        historial=[],
        **fields,
    )
    db.add(row)
    folder.ultimo_movimiento = today()
    audit(row, user, 'tarea_asignada', responsable_id=str(row.responsable_id))
    audit(folder, user, 'tarea_asignada', tarea_id=str(row.id))
    _notification(db, row.responsable_id, project.id, 'tarea_asignada', f'Tarea asignada: {row.titulo}. Fecha objetivo: {row.fecha_objetivo}. Evidencia esperada: {row.evidencia_esperada}.', f'tarea-asignada:{row.id}')
    if folder.asesor_id and folder.asesor_id != row.responsable_id:
        _notification(db, folder.asesor_id, project.id, 'tarea_asignada', f'Tarea asignada en el proyecto {project.nombre}: {row.titulo}.', f'tarea-supervision:{row.id}')
    db.commit()
    return _task_view(db, row)


@router.put('/tareas/{task_id}')
def update_project_task(task_id: UUID, payload: TaskUpdateInput, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    task = record(db, TareaIncubadora, task_id, lock=True)
    project = _manage_project(db, user, task.proyecto_id)
    check_version(task, payload.version)
    if task.estado == 'cancelada':
        fail('Una tarea cancelada es inmutable; crea una tarea nueva si hace falta.', 409)
    if task.estado == 'completada' and payload.estado != 'completada' and not admin(user):
        fail('Solo coordinación puede reabrir una tarea completada.', 403)
    if payload.estado == 'cancelada' and not (admin(user) or profile(db, user) == 'asesor'):
        fail('Solo coordinación o el asesor asignado puede cancelar tareas.', 403)
    previous = task.estado
    task.estado = payload.estado
    task.motivo_cancelacion = payload.motivo_cancelacion.strip() if payload.estado == 'cancelada' else ''
    task.actualizado_en = datetime.now(timezone.utc)
    audit(task, user, 'estado_tarea', anterior=previous, estado=task.estado, motivo=task.motivo_cancelacion)
    _notify_project(db, project, 'tarea_actualizada', f'La tarea "{task.titulo}" cambió a {task.estado}.', f'tarea-estado:{task.id}:{task.version + 1}')
    db.commit()
    return _task_view(db, task)


@router.post('/tareas/{task_id}/evidencias/{evidence_id}', status_code=201)
def submit_task_evidence(task_id: UUID, evidence_id: UUID, payload: TaskEvidenceInput, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    task = record(db, TareaIncubadora, task_id)
    project = _visible_project(db, user, task.proyecto_id)
    if user.id != task.responsable_id:
        fail('Solo la persona responsable de la tarea puede enviar evidencia.', 403)
    if task.estado in ('cancelada', 'completada'):
        fail('La tarea no admite más evidencias en su estado actual.', 409)
    if payload.documento_id:
        document = record(db, Documento, payload.documento_id)
        if document.proyecto_id != project.id:
            fail('El documento debe pertenecer al mismo expediente.', 403)
    previous = db.get(EvidenciaTareaIncubadora, evidence_id)
    fields = payload.model_dump()
    if previous:
        if previous.tarea_id != task.id or previous.enviado_por != user.id or any(getattr(previous, field) != value for field, value in fields.items()):
            fail('La evidencia ya existe con otros datos.', 409)
        return serialized(previous)
    row = EvidenciaTareaIncubadora(
        id=evidence_id, tarea_id=task.id, enviado_por=user.id, version=0, historial=[], **fields,
    )
    db.add(row)
    previous_state = task.estado
    task.estado = 'en_proceso'
    task.actualizado_en = datetime.now(timezone.utc)
    audit(task, user, 'evidencia_enviada', estado_anterior=previous_state, evidencia_id=str(row.id))
    audit(row, user, 'evidencia_enviada')
    _notify_managers(db, project, 'evidencia_pendiente', f'El emprendedor envió evidencia para la tarea "{task.titulo}".', f'evidencia-pendiente:{row.id}')
    db.commit()
    return serialized(row)


@router.put('/evidencias/{evidence_id}/revision')
def review_task_evidence(evidence_id: UUID, payload: EvidenceReviewInput, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    evidence = record(db, EvidenciaTareaIncubadora, evidence_id, lock=True)
    task = record(db, TareaIncubadora, evidence.tarea_id, lock=True)
    project = _manage_project(db, user, task.proyecto_id)
    if not admin(user) and not assigned(db, user, project.id):
        fail('La revisión requiere el asesor asignado o coordinación.', 403)
    check_version(evidence, payload.version)
    if evidence.enviado_por == user.id:
        fail('No puedes revisar tu propia evidencia.', 403)
    if evidence.estado != 'pendiente':
        fail('La evidencia ya fue revisada; solicita una nueva entrega para continuar.', 409)
    previous = evidence.estado
    evidence.estado = payload.estado
    evidence.revisado_por = user.id
    evidence.comentario_revision = payload.comentario.strip()
    evidence.revisado_en = datetime.now(timezone.utc)
    audit(evidence, user, 'revision_evidencia', anterior=previous, estado=evidence.estado)
    if payload.estado == 'aprobada':
        task.estado = 'completada'
    else:
        task.estado = 'en_proceso'
    task.actualizado_en = datetime.now(timezone.utc)
    audit(task, user, 'resultado_revision_evidencia', estado=task.estado)
    if payload.estado == 'aprobada':
        message = f'La evidencia de "{task.titulo}" fue aprobada.'
    else:
        message = f'La evidencia de "{task.titulo}" requiere cambios: {payload.comentario.strip()}'
    _notification(db, evidence.enviado_por, project.id, 'revision_evidencia', message, f'evidencia-revision:{evidence.id}:{evidence.version + 1}')
    db.commit()
    return serialized(evidence)


def _generate_due_notifications(db, user):
    day = today()
    tasks = db.execute(
        select(TareaIncubadora, Proyecto)
        .join(Proyecto, Proyecto.id == TareaIncubadora.proyecto_id)
        .where(
            TareaIncubadora.estado.in_(('pendiente', 'en_proceso')),
            or_(
                TareaIncubadora.fecha_objetivo < day,
                TareaIncubadora.fecha_objetivo == day + timedelta(days=1),
            ),
        )
    ).all()
    for task, project in tasks:
        if task.responsable_id != user.id and user.id not in _project_recipients(db, project):
            continue
        if task.fecha_objetivo < day:
            kind, label, dedup = 'tarea_vencida', 'Tarea vencida', f'tarea-vencida:{task.id}'
        else:
            kind, label, dedup = 'tarea_proxima', 'Tarea con vencimiento en 24 horas', f'tarea-proxima:{task.id}:{task.fecha_objetivo}'
        _notification(db, user.id, project.id, kind, f'{label}: {task.titulo} ({project.nombre}).', dedup)
    tomorrow = day + timedelta(days=1)
    reviews = db.execute(
        select(ExpedienteIncubadora, Proyecto)
        .join(Proyecto, Proyecto.id == ExpedienteIncubadora.proyecto_id)
        .where(
            ExpedienteIncubadora.proxima_revision == tomorrow,
            ExpedienteIncubadora.estado.in_(('activo', 'en_seguimiento')),
        )
    ).all()
    for folder, project in reviews:
        if user.id in _project_recipients(db, project):
            _notification(db, user.id, project.id, 'revision_proxima', f'La próxima revisión de {project.nombre} es mañana.', f'revision-proxima:{project.id}:{tomorrow}')
    settings = db.get(ConfiguracionIncubadora, 1)
    if settings and settings.dias_inactividad:
        folders = db.execute(
            select(ExpedienteIncubadora, Proyecto)
            .join(Proyecto, Proyecto.id == ExpedienteIncubadora.proyecto_id)
            .where(
                ExpedienteIncubadora.estado.not_in(('concluido', 'formalizado')),
                ExpedienteIncubadora.ultimo_movimiento <= day - timedelta(days=settings.dias_inactividad),
            )
        ).all()
        for folder, project in folders:
            if user.id in _project_recipients(db, project):
                _notification(db, user.id, project.id, 'proyecto_inactivo', f'{project.nombre} no registra actividad desde {folder.ultimo_movimiento}.', f'inactivo:{project.id}:{folder.ultimo_movimiento}')


@router.get('/notificaciones')
def list_notifications(
    solo_no_leidas: bool = True,
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    _generate_due_notifications(db, user)
    query = select(NotificacionIncubadora).where(NotificacionIncubadora.usuario_id == user.id)
    if solo_no_leidas:
        query = query.where(NotificacionIncubadora.leida_en.is_(None))
    rows = db.scalars(
        query.order_by(NotificacionIncubadora.creada_en.desc()).limit(limit)
    ).all()
    db.commit()
    return {'no_leidas': db.scalar(select(func.count()).select_from(NotificacionIncubadora).where(NotificacionIncubadora.usuario_id == user.id, NotificacionIncubadora.leida_en.is_(None))), 'items': [serialized(row) for row in rows]}


@router.put('/notificaciones/{notification_id}')
def mark_notification(notification_id: UUID, payload: NotificationReadInput, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    row = db.scalar(
        select(NotificacionIncubadora)
        .where(NotificacionIncubadora.id == notification_id, NotificacionIncubadora.usuario_id == user.id)
        .with_for_update()
    )
    if row is None:
        fail('Notificación no encontrada.', 404)
    row.leida_en = datetime.now(timezone.utc) if payload.leida else None
    db.commit()
    return serialized(row)


def _incomplete_steps(db, project, route_names):
    rows = db.execute(
        select(PasoRutaIncubadora, RutaPasoCatalogo)
        .join(RutaPasoCatalogo, RutaPasoCatalogo.clave == PasoRutaIncubadora.paso_clave)
        .where(
            PasoRutaIncubadora.proyecto_id == project.id,
            RutaPasoCatalogo.ruta.in_(route_names),
            RutaPasoCatalogo.activo.is_(True),
            RutaPasoCatalogo.obligatorio.is_(True),
        )
    ).all()
    return [
        catalog.clave
        for state, catalog in rows
        if state.estado not in ('completado', 'no_aplica')
    ]


@router.put('/proyectos/{key}/etapa')
def update_project_stage(key: UUID, payload: ProjectStageInput, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    project = _manage_project(db, user, key)
    folder = _ensure_folder(db, project, user)
    check_version(folder, payload.version)
    classification = db.scalar(
        select(ClasificacionIncubadora).where(ClasificacionIncubadora.proyecto_id == key)
    )
    if payload.etapa == 'en_validacion_tecnologica' and _route_for(classification) != 'tecnologica':
        fail('La validación tecnológica requiere una clasificación tecnológica confirmada.', 409)
    if payload.etapa not in ('pausado', 'canalizado') and payload.etapa not in STAGE_TRANSITIONS.get(folder.etapa, set()):
        fail('La transición de etapa no está permitida desde el estado actual.', 409)
    if folder.etapa == 'canalizado' and payload.etapa != 'canalizado':
        open_referral = db.scalar(
            select(CanalizacionIncubadora.id).where(
                CanalizacionIncubadora.proyecto_id == key,
                CanalizacionIncubadora.estado == 'abierta',
            ).limit(1)
        )
        if open_referral:
            fail('Cierra o cancela las canalizaciones antes de regresar a la ruta interna.', 409)
    if payload.etapa == 'canalizado':
        if folder.etapa in ('pausado', 'canalizado', 'concluido', 'abandonado'):
            fail('No se puede canalizar el proyecto desde su etapa actual.', 409)
        open_referral = db.scalar(
            select(CanalizacionIncubadora.id).where(
                CanalizacionIncubadora.proyecto_id == key,
                CanalizacionIncubadora.estado == 'abierta',
            ).limit(1)
        )
        if not open_referral:
            fail('Registra primero una canalización abierta.', 409)
    if payload.etapa == 'en_formalizacion':
        if classification is None or classification.tipo_confirmado is None:
            fail('Confirma la clasificación antes de iniciar formalización.', 409)
        _ensure_route_rows(db, project, user)
        route_names = (_route_for(classification), 'comun')
        missing = _incomplete_steps(db, project, route_names)
        if missing:
            fail(f'Completa o justifica los pasos obligatorios de la ruta: {", ".join(missing)}.', 409)
    if payload.etapa == 'en_operacion':
        missing = _incomplete_steps(db, project, ('comun',))
        if missing:
            fail(f'Completa o justifica los pasos obligatorios de formalización: {", ".join(missing)}.', 409)
    if payload.etapa == 'concluido':
        if classification and classification.tipo_confirmado:
            missing = _incomplete_steps(db, project, (_route_for(classification), 'comun'))
            if missing:
                fail(f'Completa o justifica los pasos obligatorios antes de concluir: {", ".join(missing)}.', 409)
        pending = db.scalar(
            select(func.count()).select_from(TareaIncubadora).where(
                TareaIncubadora.proyecto_id == key,
                TareaIncubadora.obligatoria.is_(True),
                TareaIncubadora.estado.not_in(('completada', 'cancelada')),
            )
        ) or 0
        if pending and not admin(user):
            fail('Hay tareas obligatorias pendientes; coordinación debe registrar un cierre administrativo justificado.', 409)
        open_referral = db.scalar(
            select(CanalizacionIncubadora.id).where(
                CanalizacionIncubadora.proyecto_id == key,
                CanalizacionIncubadora.estado == 'abierta',
            ).limit(1)
        )
        if open_referral:
            fail('Cierra o cancela las canalizaciones antes de concluir el proyecto.', 409)
    if payload.evidencia_documento_id:
        document = record(db, Documento, payload.evidencia_documento_id)
        if document.proyecto_id != key:
            fail('La evidencia debe pertenecer al mismo expediente.', 403)
    previous = folder.etapa
    if payload.etapa in ('pausado', 'canalizado'):
        folder.etapa_previa = previous
    elif previous in ('pausado', 'canalizado'):
        folder.etapa_previa = None
    folder.etapa = payload.etapa
    folder.motivo = payload.motivo.strip()
    folder.fecha_estado = today()
    folder.ultimo_movimiento = today()
    if payload.etapa == 'pausado':
        folder.estado = 'pausado'
    elif payload.etapa in ('concluido', 'abandonado'):
        folder.estado = 'concluido'
    elif payload.etapa == 'en_operacion':
        folder.estado = 'formalizado'
    elif folder.estado in ('pausado', 'concluido', 'formalizado'):
        folder.estado = 'en_seguimiento'
    audit(
        folder, user, 'cambio_etapa', anterior=previous, etapa=folder.etapa,
        motivo=folder.motivo,
        evidencia_documento_id=str(payload.evidencia_documento_id) if payload.evidencia_documento_id else None,
        evidencia_url=payload.evidencia_url,
    )
    _notify_project(db, project, 'cambio_etapa', f'La etapa del proyecto cambió a {payload.etapa.replace("_", " ")}.', f'etapa:{key}:{folder.version + 1}')
    db.commit()
    return serialized(folder)


@router.put('/proyectos/{key}/canalizaciones/{referral_id}')
def save_referral_workflow(key: UUID, referral_id: UUID, payload: ReferralWorkflowInput, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    project = _manage_project(db, user, key)
    attention = record(db, AtencionIncubadora, payload.atencion_id)
    if attention.proyecto_id != project.id or attention.tipo != 'canalizacion':
        fail('Enlaza una atención de canalización del mismo proyecto.', 422)
    if payload.fecha > today():
        fail('La fecha de canalización no puede ser futura.', 422)
    if payload.documento_id:
        document = record(db, Documento, payload.documento_id)
        if document.proyecto_id != project.id:
            fail('El documento debe pertenecer al mismo expediente.', 403)
    row = db.scalar(
        select(CanalizacionIncubadora)
        .where(CanalizacionIncubadora.id == referral_id)
        .with_for_update()
    )
    created = row is None
    if payload.fecha_objetivo < today() and (row is None or payload.estado == 'abierta'):
        fail('La fecha objetivo debe ser futura mientras la canalización continúe abierta.', 422)
    fields = payload.model_dump(exclude={'version', 'estado', 'resultado', 'motivo_cancelacion'})
    if row:
        if row.proyecto_id != project.id or row.atencion_id != payload.atencion_id:
            fail('Conserva el origen de la canalización.', 409)
        check_version(row, payload.version)
        if row.estado != 'abierta':
            fail('Una canalización cerrada o cancelada es inmutable.', 409)
        for name, value in fields.items():
            setattr(row, name, value)
    elif payload.version:
        fail('La canalización no existe.', 404)
    else:
        if payload.estado != 'abierta':
            fail('Una canalización debe crearse abierta.', 422)
        row = CanalizacionIncubadora(
            id=referral_id,
            proyecto_id=project.id,
            estado='abierta',
            resultado='',
            motivo_cancelacion='',
            version=0,
            historial=[],
            **fields,
        )
        db.add(row)
    if payload.estado in ('cerrada', 'cancelada'):
        row.estado = payload.estado
        row.resultado = payload.resultado.strip()
        row.motivo_cancelacion = payload.motivo_cancelacion.strip()
        row.cerrada_en = datetime.now(timezone.utc)
        row.cerrada_por = user.id
    if row.estado == 'abierta':
        folder = _ensure_folder(db, project, user)
        if folder.etapa not in ('canalizado', 'pausado'):
            folder.etapa_previa = folder.etapa
            folder.etapa = 'canalizado'
        folder.ultimo_movimiento = today()
        audit(folder, user, 'canalizacion_abierta', canalizacion_id=str(row.id))
        if created:
            followup = TareaIncubadora(
                id=uuid4(),
                proyecto_id=project.id,
                atencion_id=attention.id,
                titulo=f'Regresar con resultado de canalización: {row.destino}'[:180],
                descripcion=row.motivo,
                responsable_id=project.usuario_id,
                fecha_objetivo=row.fecha_objetivo,
                evidencia_esperada=row.resultado_esperado[:1000],
                obligatoria=True,
                estado='pendiente',
                creado_por=user.id,
                version=0,
                historial=[],
            )
            db.add(followup)
            audit(followup, user, 'tarea_canalizacion', canalizacion_id=str(row.id))
            _notification(db, project.usuario_id, project.id, 'canalizacion_creada', f'Canalización a {row.destino}: {row.motivo}. Lleva: {row.informacion_requerida}. Regresa con: {row.resultado_esperado}.', f'canalizacion:{row.id}')
            _notification(db, project.usuario_id, project.id, 'tarea_asignada', f'Tarea asignada: {followup.titulo}. Fecha objetivo: {followup.fecha_objetivo}. Evidencia esperada: {followup.evidencia_esperada}.', f'tarea-asignada:{followup.id}')
    else:
        remaining = db.scalar(
            select(CanalizacionIncubadora.id).where(
                CanalizacionIncubadora.proyecto_id == project.id,
                CanalizacionIncubadora.estado == 'abierta',
                CanalizacionIncubadora.id != row.id,
            ).limit(1)
        )
        folder = db.scalar(
            select(ExpedienteIncubadora)
            .where(ExpedienteIncubadora.proyecto_id == project.id)
            .with_for_update()
        )
        if not remaining and folder and folder.etapa == 'canalizado':
            folder.etapa = folder.etapa_previa or 'diagnostico'
            folder.etapa_previa = None
            folder.ultimo_movimiento = today()
            audit(folder, user, 'canalizacion_resuelta', etapa=folder.etapa, canalizacion_id=str(row.id))
    audit(row, user, 'canalizacion', estado=row.estado, resultado=row.resultado, motivo_cancelacion=row.motivo_cancelacion)
    if row.estado in ('cerrada', 'cancelada'):
        _notify_project(db, project, 'canalizacion_resuelta', f'La canalización a {row.destino} quedó {row.estado}. Resultado: {row.resultado or row.motivo_cancelacion}.', f'canalizacion-resuelta:{row.id}:{row.version + 1}')
    db.commit()
    return serialized(row)


@router.get('/dashboard')
def incubation_dashboard(
    vista: str = Query('semana', pattern='^(semana|hoy|vencidos|inactivos|todos)$'),
    tipo_proyecto: str | None = Query(None, pattern='^(normal|base_tecnologica)$'),
    etapa: str | None = None,
    estado: str | None = None,
    asesor_id: UUID | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    is_admin = admin(user)
    is_advisor = profile(db, user) == 'asesor'
    if not is_admin and not is_advisor:
        fail('El dashboard está disponible para coordinación y asesores.', 403)
    if desde and hasta and desde > hasta:
        fail('La fecha inicial no puede ser posterior a la final.', 422)
    query = select(Proyecto, ExpedienteIncubadora).outerjoin(
        ExpedienteIncubadora, ExpedienteIncubadora.proyecto_id == Proyecto.id
    )
    if is_advisor:
        query = query.where(ExpedienteIncubadora.asesor_id == user.id)
    elif asesor_id:
        query = query.where(ExpedienteIncubadora.asesor_id == asesor_id)
    if etapa:
        query = query.where(ExpedienteIncubadora.etapa == etapa)
    if estado:
        query = query.where(ExpedienteIncubadora.estado == estado)
    if desde:
        query = query.where(ExpedienteIncubadora.proxima_revision >= desde)
    if hasta:
        query = query.where(ExpedienteIncubadora.proxima_revision <= hasta)
    pairs = db.execute(query.order_by(Proyecto.nombre)).all()
    classification_map = {
        row.proyecto_id: row.tipo_confirmado
        for row in db.scalars(select(ClasificacionIncubadora)).all()
    }
    if tipo_proyecto:
        pairs = [(project, folder) for project, folder in pairs if classification_map.get(project.id) == tipo_proyecto]
    day = today()
    first = day - timedelta(days=day.weekday())
    settings = db.get(ConfiguracionIncubadora, 1)
    filtered = []
    for project, folder in pairs:
        review = folder.proxima_revision if folder else None
        if vista == 'hoy' and review != day:
            continue
        if vista == 'semana' and (review is None or not first <= review <= first + timedelta(days=6)):
            continue
        if vista == 'vencidos' and (review is None or review >= day):
            continue
        if vista == 'inactivos':
            if not folder or not inactive(folder, settings.dias_inactividad if settings else None, day):
                continue
        filtered.append((project, folder))
    project_ids = [project.id for project, _ in filtered]
    tasks = db.scalars(
        select(TareaIncubadora).where(
            TareaIncubadora.proyecto_id.in_(project_ids or [UUID(int=0)]),
            TareaIncubadora.estado.in_(('pendiente', 'en_proceso')),
        )
    ).all()
    referrals = db.scalars(
        select(CanalizacionIncubadora).where(
            CanalizacionIncubadora.proyecto_id.in_(project_ids or [UUID(int=0)]),
            CanalizacionIncubadora.estado == 'abierta',
        )
    ).all()
    pending_evidence = db.execute(
        select(EvidenciaTareaIncubadora, TareaIncubadora)
        .join(TareaIncubadora, TareaIncubadora.id == EvidenciaTareaIncubadora.tarea_id)
        .where(
            TareaIncubadora.proyecto_id.in_(project_ids or [UUID(int=0)]),
            EvidenciaTareaIncubadora.estado == 'pendiente',
        )
    ).all()
    task_counts = Counter(task.proyecto_id for task in tasks)
    overdue_counts = Counter(task.proyecto_id for task in tasks if task.fecha_objetivo < day)
    referral_counts = Counter(referral.proyecto_id for referral in referrals)
    evidence_counts = Counter(task.proyecto_id for _, task in pending_evidence)
    items = [
        {
            'proyecto_id': str(project.id),
            'nombre': project.nombre,
            'titular_id': str(project.usuario_id),
            'tipo_proyecto': classification_map.get(project.id),
            'etapa': folder.etapa if folder else 'registrado',
            'estado': folder.estado if folder else 'activo',
            'asesor_id': str(folder.asesor_id) if folder and folder.asesor_id else None,
            'proxima_revision': folder.proxima_revision.isoformat() if folder and folder.proxima_revision else None,
            'ultimo_movimiento': folder.ultimo_movimiento.isoformat() if folder else None,
            'tareas_abiertas': task_counts[project.id],
            'tareas_vencidas': overdue_counts[project.id],
            'canalizaciones_abiertas': referral_counts[project.id],
            'evidencias_pendientes': evidence_counts[project.id],
        }
        for project, folder in filtered
    ]
    return {
        'vista': vista,
        'items': items,
        'resumen': {
            'proyectos': len(items),
            'revisiones_hoy': sum(item['proxima_revision'] == day.isoformat() for item in items),
            'tareas_atrasadas': sum(item['tareas_vencidas'] for item in items),
            'canalizaciones_abiertas': sum(item['canalizaciones_abiertas'] for item in items),
            'evidencias_pendientes': sum(item['evidencias_pendientes'] for item in items),
            'sin_actividad': sum(
                bool(item['ultimo_movimiento'] and settings and settings.dias_inactividad
                     and (day - date.fromisoformat(item['ultimo_movimiento'])).days >= settings.dias_inactividad)
                for item in items
            ),
        },
        'filtros': {'tipo_proyecto': tipo_proyecto, 'etapa': etapa, 'estado': estado, 'desde': desde, 'hasta': hasta},
    }


@router.get('/reportes')
def incubation_reports(
    desde: date | None = None,
    hasta: date | None = None,
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    if not admin(user):
        fail('Los reportes institucionales requieren coordinación.', 403)
    if desde and hasta and desde > hasta:
        fail('La fecha inicial no puede ser posterior a la final.', 422)
    query = select(Proyecto)
    if desde:
        query = query.where(Proyecto.creado_en >= datetime.combine(desde, time.min))
    if hasta:
        query = query.where(Proyecto.creado_en < datetime.combine(hasta + timedelta(days=1), time.min))
    projects = db.scalars(query).all()
    project_ids = [project.id for project in projects]
    classification_rows = db.scalars(
        select(ClasificacionIncubadora).where(ClasificacionIncubadora.proyecto_id.in_(project_ids or [UUID(int=0)]))
    ).all()
    classifications = {row.proyecto_id: row for row in classification_rows}
    calculations = db.scalars(
        select(CalculoEconomicoIncubadora).where(CalculoEconomicoIncubadora.proyecto_id.in_(project_ids or [UUID(int=0)]))
    ).all()
    latest_calculations = {}
    for calculation in calculations:
        if calculation.proyecto_id not in latest_calculations or calculation.version > latest_calculations[calculation.proyecto_id].version:
            latest_calculations[calculation.proyecto_id] = calculation
    tasks = db.scalars(
        select(TareaIncubadora).where(TareaIncubadora.proyecto_id.in_(project_ids or [UUID(int=0)]))
    ).all()
    referrals = db.scalars(
        select(CanalizacionIncubadora).where(CanalizacionIncubadora.proyecto_id.in_(project_ids or [UUID(int=0)]))
    ).all()
    folder_rows = db.scalars(
        select(ExpedienteIncubadora).where(ExpedienteIncubadora.proyecto_id.in_(project_ids or [UUID(int=0)]))
    ).all()
    folders = {row.proyecto_id: row for row in folder_rows}
    route_steps = db.execute(
        select(PasoRutaIncubadora, RutaPasoCatalogo)
        .join(RutaPasoCatalogo, RutaPasoCatalogo.clave == PasoRutaIncubadora.paso_clave)
        .where(PasoRutaIncubadora.proyecto_id.in_(project_ids or [UUID(int=0)]))
    ).all()
    classification_counts = Counter(
        row.tipo_confirmado or 'pendiente_revision' for row in classification_rows
    )
    signal_counts = Counter(row.semaforo for row in latest_calculations.values())
    task_counts = Counter(row.estado for row in tasks)
    referral_counts = Counter((row.tipo_necesidad or 'sin_clasificar', row.estado) for row in referrals)
    stage_elapsed = defaultdict(list)
    for folder in folders.values():
        history = sorted(
            (entry for entry in folder.historial or [] if entry.get('accion') == 'cambio_etapa'),
            key=lambda entry: entry.get('fecha', ''),
        )
        previous_time = None
        previous_stage = None
        for entry in history:
            try:
                event_time = datetime.fromisoformat(entry['fecha'])
            except (KeyError, TypeError, ValueError):
                continue
            if previous_time is not None and previous_stage:
                stage_elapsed[previous_stage].append(max(0, (event_time - previous_time).days))
            previous_time = event_time
            previous_stage = entry.get('etapa')
    total_tasks = len(tasks)
    completed_tasks = task_counts['completada']
    referral_days = [
        (row.cerrada_en.date() - row.fecha).days
        for row in referrals
        if row.estado == 'cerrada' and row.cerrada_en
    ]
    return {
        'proyectos': len(projects),
        'clasificacion': dict(classification_counts),
        'semaforo_calculadora': dict(signal_counts),
        'tareas': dict(task_counts),
        'porcentaje_tareas_completadas': round(completed_tasks / total_tasks * 100, 2) if total_tasks else 0,
        'canalizaciones': {
            'por_tipo_y_estado': {
                f'{kind}:{state}': count
                for (kind, state), count in referral_counts.items()
            },
            'tiempo_resolucion_promedio_dias': round(sum(referral_days) / len(referral_days), 2) if referral_days else None,
        },
        'llegada_a_etapa': {
            stage: sum(folder.etapa == stage for folder in folders.values())
            for stage in ('en_formalizacion', 'en_operacion', 'concluido')
        },
        'tiempo_promedio_por_etapa_dias': {
            stage: round(sum(days) / len(days), 2) for stage, days in stage_elapsed.items() if days
        },
        'validacion_tecnica': {
            'paso_T3_completado': sum(state.estado == 'completado' for state, catalog in route_steps if catalog.clave == 'T3'),
            'propiedad_intelectual_T5_completada': sum(state.estado == 'completado' for state, catalog in route_steps if catalog.clave == 'T5'),
            'regulacion_certificacion_T6_completada': sum(state.estado == 'completado' for state, catalog in route_steps if catalog.clave == 'T6'),
        },
        'periodo': {'desde': desde, 'hasta': hasta},
        'aviso': 'El periodo filtra por fecha de creación del proyecto; los estados reflejan la situación actual.',
    }


@router.get('/proyectos/{key}/resumen.pdf')
def project_summary_pdf(key: UUID, db: Session = Depends(get_db), user: Usuario = Depends(get_current_user)):
    project = _visible_project(db, user, key)
    folder = db.scalar(
        select(ExpedienteIncubadora).where(ExpedienteIncubadora.proyecto_id == key)
    )
    classification = db.scalar(
        select(ClasificacionIncubadora).where(ClasificacionIncubadora.proyecto_id == key)
    )
    calculations = db.scalars(
        select(CalculoEconomicoIncubadora)
        .where(CalculoEconomicoIncubadora.proyecto_id == key)
        .order_by(CalculoEconomicoIncubadora.version)
    ).all()
    route, _, route_created = _ensure_route_rows(db, project, user)
    if route_created:
        db.commit()
    tasks = db.scalars(
        select(TareaIncubadora).where(TareaIncubadora.proyecto_id == key).order_by(TareaIncubadora.fecha_objetivo)
    ).all()
    referrals = db.scalars(
        select(CanalizacionIncubadora).where(CanalizacionIncubadora.proyecto_id == key).order_by(CanalizacionIncubadora.fecha)
    ).all()
    attentions = db.scalars(
        select(AtencionIncubadora).where(AtencionIncubadora.proyecto_id == key).order_by(AtencionIncubadora.fecha)
    ).all()
    from app.modules.incubadora.project_report_pdf import build_project_summary_pdf
    pdf = build_project_summary_pdf(
        project, folder, classification, calculations, route, tasks, referrals, attentions,
    )
    return Response(
        pdf,
        media_type='application/pdf',
        headers={
            'Content-Disposition': 'attachment; filename="resumen-proyecto.pdf"',
            'Cache-Control': 'no-store',
        },
    )
