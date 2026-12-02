from datetime import date
from decimal import Decimal
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import Field, StrictBool, StrictInt, field_validator, model_validator

from app.schemas.innovatec import Input


RouteType = Literal['normal', 'tecnologica', 'comun']
ProjectType = Literal['normal', 'base_tecnologica']


class CalculatorInput(Input):
    version: StrictInt = Field(ge=0)
    inversion_inicial: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    costos_fijos: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    costo_variable_unitario: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    precio_venta: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    unidades_estimadas: StrictInt = Field(ge=0, le=100000000)
    observaciones: str = Field(default='', max_length=500)


class ClassificationInput(Input):
    version: StrictInt = Field(ge=0)
    tipo_solicitado: Literal['normal', 'base_tecnologica', 'no_seguro']
    respuesta_tecnologia: StrictBool | None = None
    respuesta_prototipo: StrictBool | None = None
    respuesta_propiedad_intelectual: StrictBool | None = None

    @model_validator(mode='after')
    def uncertain_requires_answers(self):
        if self.tipo_solicitado == 'no_seguro' and any(
            answer is None for answer in (
                self.respuesta_tecnologia,
                self.respuesta_prototipo,
                self.respuesta_propiedad_intelectual,
            )
        ):
            raise ValueError('Responde las tres preguntas para sugerir una clasificación.')
        return self


class ClassificationReviewInput(Input):
    version: StrictInt = Field(ge=1)
    tipo_confirmado: ProjectType
    motivo_cambio: str = Field(default='', max_length=3000)


class RouteCatalogInput(Input):
    version: StrictInt = Field(ge=0)
    ruta: RouteType
    titulo: str = Field(min_length=1, max_length=180)
    contenido: str = Field(min_length=1, max_length=3000)
    criterio_salida: str = Field(min_length=1, max_length=3000)
    orden: StrictInt = Field(ge=1, le=1000)
    obligatorio: StrictBool = True
    activo: StrictBool = True


class RouteStepInput(Input):
    version: StrictInt = Field(ge=0)
    estado: Literal['en_curso', 'en_revision', 'completado', 'no_aplica', 'requiere_correccion']
    documento_id: UUID | None = None
    evidencia_url: str = Field(default='', max_length=2000)
    evidencia_texto: str = Field(default='', max_length=3000)
    justificacion: str = Field(default='', max_length=3000)
    observacion_revision: str = Field(default='', max_length=3000)

    @field_validator('evidencia_url')
    @classmethod
    def safe_link(cls, value):
        if not value:
            return value
        try:
            url = urlsplit(value)
            if url.scheme not in ('https', 'http') or not url.hostname or url.username or url.password:
                raise ValueError()
            url.port
        except ValueError:
            raise ValueError('La evidencia debe ser un enlace HTTP/HTTPS sin credenciales.') from None
        return value

    @model_validator(mode='after')
    def evidence_and_skip_reason(self):
        if self.estado == 'en_revision' and not (self.documento_id or self.evidencia_url or self.evidencia_texto.strip()):
            raise ValueError('Agrega evidencia antes de solicitar revisión.')
        if self.estado == 'no_aplica' and not self.justificacion.strip():
            raise ValueError('Justifica por qué el paso no aplica.')
        return self


class TaskInput(Input):
    version: StrictInt = Field(ge=0)
    titulo: str = Field(min_length=1, max_length=180)
    descripcion: str = Field(default='', max_length=3000)
    responsable_id: UUID
    fecha_objetivo: date
    evidencia_esperada: str = Field(min_length=1, max_length=1000)
    obligatoria: StrictBool = True
    atencion_id: UUID | None = None


class TaskUpdateInput(Input):
    version: StrictInt = Field(ge=1)
    estado: Literal['pendiente', 'en_proceso', 'cancelada']
    motivo_cancelacion: str = Field(default='', max_length=3000)

    @model_validator(mode='after')
    def cancellation_reason(self):
        if self.estado == 'cancelada' and not self.motivo_cancelacion.strip():
            raise ValueError('Indica el motivo de cancelación.')
        return self


class TaskEvidenceInput(Input):
    documento_id: UUID | None = None
    enlace: str = Field(default='', max_length=2000)
    nota: str = Field(default='', max_length=3000)

    @field_validator('enlace')
    @classmethod
    def safe_link(cls, value):
        if not value:
            return value
        try:
            url = urlsplit(value)
            if url.scheme not in ('https', 'http') or not url.hostname or url.username or url.password:
                raise ValueError()
            url.port
        except ValueError:
            raise ValueError('La evidencia debe ser un enlace HTTP/HTTPS sin credenciales.') from None
        return value

    @model_validator(mode='after')
    def evidence_required(self):
        if not (self.documento_id or self.enlace or self.nota.strip()):
            raise ValueError('Adjunta un archivo, enlace o nota como evidencia.')
        return self


class EvidenceReviewInput(Input):
    version: StrictInt = Field(ge=1)
    estado: Literal['aprobada', 'rechazada', 'correccion_solicitada']
    comentario: str = Field(default='', max_length=3000)

    @model_validator(mode='after')
    def comments_for_rejection(self):
        if self.estado != 'aprobada' and not self.comentario.strip():
            raise ValueError('Explica qué debe corregirse o por qué se rechaza la evidencia.')
        return self


class ProjectStageInput(Input):
    version: StrictInt = Field(ge=0)
    etapa: Literal[
        'registrado', 'diagnostico', 'revision_economica', 'en_desarrollo',
        'en_validacion', 'en_validacion_tecnologica', 'en_formalizacion',
        'en_operacion', 'canalizado', 'pausado', 'abandonado', 'concluido',
    ]
    motivo: str = Field(min_length=1, max_length=3000)
    evidencia_documento_id: UUID | None = None
    evidencia_url: str = Field(default='', max_length=2000)

    @field_validator('evidencia_url')
    @classmethod
    def safe_link(cls, value):
        if not value:
            return value
        try:
            url = urlsplit(value)
            if url.scheme not in ('https', 'http') or not url.hostname or url.username or url.password:
                raise ValueError()
            url.port
        except ValueError:
            raise ValueError('La evidencia debe ser un enlace HTTP/HTTPS sin credenciales.') from None
        return value


class NotificationReadInput(Input):
    leida: StrictBool = True


class ReferralWorkflowInput(Input):
    version: StrictInt = Field(ge=0)
    atencion_id: UUID
    destino: str = Field(min_length=1, max_length=300)
    motivo: str = Field(min_length=1, max_length=3000)
    tipo_necesidad: str = Field(min_length=1, max_length=120)
    fecha: date
    fecha_objetivo: date
    informacion_requerida: str = Field(min_length=1, max_length=3000)
    resultado_esperado: str = Field(min_length=1, max_length=3000)
    siguiente_accion: str = Field(min_length=1, max_length=3000)
    documento_id: UUID | None = None
    evidencia_url: str = Field(default='', max_length=2000)
    resultado: str = Field(default='', max_length=3000)
    estado: Literal['abierta', 'cerrada', 'cancelada'] = 'abierta'
    motivo_cancelacion: str = Field(default='', max_length=3000)

    @field_validator('evidencia_url')
    @classmethod
    def safe_link(cls, value):
        if not value:
            return value
        try:
            url = urlsplit(value)
            if url.scheme not in ('https', 'http') or not url.hostname or url.username or url.password:
                raise ValueError()
            url.port
        except ValueError:
            raise ValueError('La evidencia debe ser un enlace HTTP/HTTPS sin credenciales.') from None
        return value

    @model_validator(mode='after')
    def lifecycle(self):
        if self.fecha_objetivo < self.fecha:
            raise ValueError('La fecha objetivo no puede ser anterior a la canalización.')
        if self.estado == 'cerrada' and not self.resultado.strip():
            raise ValueError('Registra el resultado antes de cerrar la canalización.')
        if self.estado == 'cancelada' and not self.motivo_cancelacion.strip():
            raise ValueError('Indica el motivo de cancelación.')
        return self
