import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../../shared/api/client.js';
import { usePortal } from '../../shared/portal/PortalContext.jsx';
import { usePortalRoute } from '../../shared/portal/PortalLayout.jsx';
import { Badge, Field, Form, Panel, Skeleton, Table, TextArea, exportCSV, formValues } from '../../shared/portal/ui.jsx';
import { today, uid } from '../../shared/portal/data.js';
import { useAction, useRemote } from '../innovatec/api.js';

const stages = [
  ['registrado', 'Registrado'], ['diagnostico', 'Diagnóstico'], ['revision_economica', 'Revisión económica'],
  ['en_desarrollo', 'En desarrollo'], ['en_validacion', 'En validación'],
  ['en_validacion_tecnologica', 'En validación tecnológica'], ['en_formalizacion', 'En formalización'],
  ['en_operacion', 'En operación'], ['canalizado', 'Canalizado'], ['pausado', 'Pausado'],
  ['abandonado', 'Abandonado'], ['concluido', 'Concluido'],
];
const taskStates = { pendiente: 'Pendiente', en_proceso: 'En proceso', completada: 'Completada', cancelada: 'Cancelada' };
const routeStates = { pendiente: 'Pendiente', en_curso: 'En proceso', en_revision: 'En revisión', completado: 'Cumplido', no_aplica: 'No aplica', requiere_correccion: 'Requiere corrección' };
const label = values => values.map(([value, name]) => <option value={value} key={value}>{name}</option>);
const message = (remote, action) => <>{remote?.error && <p className="error" role="alert">{remote.error}</p>}{action?.error && <p className="error" role="alert">{action.error}</p>}{action?.notice && <p className="notice" role="status">{action.notice}</p>}</>;

export function EconomicWorkflow({ projectId, folder, canManage, canOwn, onChanged }) {
  const { data } = usePortal();
  const calculation = useRemote(`/portal/incubadora/proyectos/${projectId}/calculadora`);
  const classification = useRemote(`/portal/incubadora/proyectos/${projectId}/clasificacion`);
  const action = useAction();
  const [requestedType, setRequestedType] = useState('normal');
  const current = classification.data;
  const latest = calculation.data?.historial?.at(-1);
  const docs = (data.documents || []).filter(document => document.proyecto_id === projectId);
  useEffect(() => {
    if (current?.tipo_solicitado) setRequestedType(current.tipo_solicitado);
  }, [current?.tipo_solicitado]);

  async function saveCalculation(event) {
    event.preventDefault();
    const values = formValues(event);
    const result = await action.run(
      async () => (await api.post(`/portal/incubadora/proyectos/${projectId}/calculadora`, {
        ...values, version: calculation.data?.version_actual ?? 0, unidades_estimadas: Number(values.unidades_estimadas),
      })).data,
      'Cálculo guardado como una nueva versión.',
    );
    if (result) { calculation.reload(); onChanged?.(); }
  }

  async function saveClassification(event) {
    event.preventDefault();
    const values = formValues(event);
    const booleanValue = value => value === '' ? null : value === 'true';
    const result = await action.run(
      async () => (await api.put(`/portal/incubadora/proyectos/${projectId}/clasificacion`, {
        version: current?.version || 0,
        tipo_solicitado: requestedType,
        respuesta_tecnologia: requestedType === 'no_seguro' ? booleanValue(values.respuesta_tecnologia) : null,
        respuesta_prototipo: requestedType === 'no_seguro' ? booleanValue(values.respuesta_prototipo) : null,
        respuesta_propiedad_intelectual: requestedType === 'no_seguro' ? booleanValue(values.respuesta_propiedad_intelectual) : null,
      })).data,
      'Clasificación enviada para revisión.',
    );
    if (result) { classification.reload(); onChanged?.(); }
  }

  async function reviewClassification(event) {
    event.preventDefault();
    const values = formValues(event);
    const result = await action.run(
      async () => (await api.put(`/portal/incubadora/proyectos/${projectId}/clasificacion/revision`, {
        version: current.version,
        tipo_confirmado: values.tipo_confirmado,
        motivo_cambio: values.motivo_cambio,
      })).data,
      'Clasificación confirmada; ya está disponible la ruta correspondiente.',
    );
    if (result) { classification.reload(); onChanged?.(); }
  }

  return <section className="incubation-workspace" aria-label="Ruta emprendedora">
    {message(null, action)}
    <Panel title="Calculadora económica preliminar">
      <p>Estimación mensual orientativa; no es un dictamen financiero. Los supuestos se guardan por versión.</p>
      {calculation.loading ? <Skeleton /> : canOwn ? <Form className="form-stack" onSubmit={saveCalculation} busy={action.busy}>
        <div className="form-grid">
          <Field label="Inversión inicial estimada" name="inversion_inicial" type="number" min="0" step="0.01" required defaultValue={latest?.inversion_inicial ?? 0} />
          <Field label="Costos fijos mensuales" name="costos_fijos" type="number" min="0" step="0.01" required defaultValue={latest?.costos_fijos ?? 0} />
          <Field label="Costo variable unitario" name="costo_variable_unitario" type="number" min="0" step="0.01" required defaultValue={latest?.costo_variable_unitario ?? 0} />
          <Field label="Precio de venta unitario" name="precio_venta" type="number" min="0.01" step="0.01" required defaultValue={latest?.precio_venta ?? ''} />
          <Field label="Unidades estimadas por mes" name="unidades_estimadas" type="number" min="0" max="100000000" step="1" required defaultValue={latest?.unidades_estimadas ?? 0} />
        </div>
        <TextArea label="Observaciones (máximo 500 caracteres)" name="observaciones" maxLength={500} defaultValue={latest?.observaciones || ''} />
        <button className="button">Calcular y guardar versión {(calculation.data?.version_actual ?? 0) + 1}</button>
      </Form> : <p>La captura de supuestos económicos corresponde a la persona titular del proyecto.</p>}
      {latest && <div className="workflow-results">
        <h3>Resultado de la versión {latest.version}</h3>
        <Badge>{({ rojo: 'Rojo — revisar supuestos', amarillo: 'Amarillo — viabilidad débil', verde: 'Verde — viabilidad preliminar' })[latest.semaforo]}</Badge>
        <p>Ingreso mensual: {latest.ingreso_mensual} · Costo total: {latest.costo_total_mensual} · Utilidad: {latest.utilidad_mensual}</p>
        <p>Margen: {latest.margen_porcentaje ?? 'No disponible'}% · Punto de equilibrio: {latest.punto_equilibrio_unidades ?? 'No disponible'} unidades · Recuperación: {latest.meses_recuperacion ?? 'No disponible'} meses</p>
        <p className="helper">Umbral administrable: margen {calculation.data.umbral_margen}% y recuperación máxima {calculation.data.recuperacion_meses_max} meses. El semáforo orienta y no bloquea la existencia del proyecto.</p>
        <details><summary>Historial de cálculos</summary><Table headings={['Versión', 'Ingreso', 'Costo total', 'Utilidad', 'Margen', 'Punto de equilibrio', 'Recuperación', 'Semáforo']}>{calculation.data.historial.map(item => <tr key={item.id}><td>{item.version}</td><td>{item.ingreso_mensual}</td><td>{item.costo_total_mensual}</td><td>{item.utilidad_mensual}</td><td>{item.margen_porcentaje ?? '—'}</td><td>{item.punto_equilibrio_unidades ?? '—'}</td><td>{item.meses_recuperacion ?? '—'}</td><td>{item.semaforo}</td></tr>)}</Table></details>
      </div>}
    </Panel>

    <Panel title="Clasificación del proyecto">
      {current && <p>Solicitada: <strong>{current.tipo_solicitado.replace('_', ' ')}</strong> · Sugerida: <strong>{current.tipo_sugerido?.replace('_', ' ') || 'pendiente'}</strong> · Confirmada: <strong>{current.tipo_confirmado?.replace('_', ' ') || 'pendiente de revisión'}</strong></p>}
      {!canManage && !current?.tipo_confirmado && <Form className="form-stack" onSubmit={saveClassification} busy={action.busy}>
        <Field label="¿Cómo clasificarías tu proyecto?" name="tipo_solicitado" value={requestedType} onChange={event => setRequestedType(event.target.value)}>{label([['normal', 'Proyecto normal'], ['base_tecnologica', 'Base tecnológica'], ['no_seguro', 'No estoy seguro']])}</Field>
        {requestedType === 'no_seguro' && <>
          <Field label="¿Depende principalmente de software, hardware, ciencia, ingeniería o proceso técnico especializado?" name="respuesta_tecnologia" required defaultValue={current?.respuesta_tecnologia == null ? '' : String(current.respuesta_tecnologia)}>{label([['', 'Selecciona'], ['true', 'Sí'], ['false', 'No']])}</Field>
          <Field label="¿Requiere prototipo, pruebas técnicas, laboratorio, certificación u homologación para escalar?" name="respuesta_prototipo" required defaultValue={current?.respuesta_prototipo == null ? '' : String(current.respuesta_prototipo)}>{label([['', 'Selecciona'], ['true', 'Sí'], ['false', 'No']])}</Field>
          <Field label="¿Tiene tecnología, software, diseño, know-how o invención que podría protegerse?" name="respuesta_propiedad_intelectual" required defaultValue={current?.respuesta_propiedad_intelectual == null ? '' : String(current.respuesta_propiedad_intelectual)}>{label([['', 'Selecciona'], ['true', 'Sí'], ['false', 'No']])}</Field>
          <p className="helper">Dos o tres respuestas afirmativas sugieren base tecnológica; cero o una sugieren proyecto normal.</p>
        </>}
        {!canManage && <button className="button" disabled={!latest}>Enviar para confirmación docente</button>}
      </Form>}
      {canManage && current && !current.tipo_confirmado && <Form className="form-stack" onSubmit={reviewClassification} busy={action.busy}>
        <Field label="Clasificación confirmada" name="tipo_confirmado" defaultValue={current.tipo_sugerido || (current.tipo_solicitado === 'no_seguro' ? 'normal' : current.tipo_solicitado)}>{label([['normal', 'Proyecto normal'], ['base_tecnologica', 'Base tecnológica']])}</Field>
        <TextArea label="Justificación (obligatoria si se cambia la sugerencia)" name="motivo_cambio" maxLength={3000} />
        <button className="button">Confirmar clasificación</button>
      </Form>}
    </Panel>

    {current?.tipo_confirmado && <ProjectRoute projectId={projectId} canManage={canManage} canEdit={canOwn || canManage} docs={docs} onChanged={onChanged} />}
    {folder && <StageForm projectId={projectId} folder={folder} canManage={canManage} docs={docs} onChanged={onChanged} />}
  </section>;
}

function ProjectRoute({ projectId, canManage, canEdit, docs, onChanged }) {
  const remote = useRemote(`/portal/incubadora/proyectos/${projectId}/ruta`), action = useAction();
  const route = remote.data;
  async function updateStep(event, step) {
    event.preventDefault();
    const values = formValues(event);
    const result = await action.run(async () => (await api.put(`/portal/incubadora/proyectos/${projectId}/ruta/${step.paso_clave}`, {
      ...values,
      version: step.version,
      documento_id: values.documento_id || null,
    })).data);
    if (result) { remote.reload(); onChanged?.(); }
  }
  return <Panel title="Ruta condicional y formalización">
    {message(remote, action)}
    {remote.loading ? <Skeleton /> : route?.pasos?.length ? <div className="route-steps">
      <p>Ruta activa: <strong>{route.tipo_ruta === 'base_tecnologica' ? 'Base tecnológica' : 'Normal'}</strong> → formalización común.</p>
      {route.pasos.map(step => {
        const ownerForm = !canManage;
        const statusOptions = ownerForm
          ? [['en_curso', 'En proceso'], ['en_revision', 'Enviar evidencia a revisión']]
          : [['completado', 'Cumplido con evidencia'], ['no_aplica', 'No aplica (justificar)'], ['requiere_correccion', 'Solicitar corrección']];
        return <details key={step.paso_clave} className="workflow-step">
          <summary>{step.paso_clave} · {step.titulo} · {routeStates[step.estado]}</summary>
          <p>{step.contenido}</p><p><strong>Criterio de salida:</strong> {step.criterio_salida}</p>
          {step.observacion_revision && <p className="error">{step.observacion_revision}</p>}
          {canManage && step.estado === 'en_revision' && <p>Hay evidencia del emprendedor pendiente de aprobación o corrección.</p>}
          {canEdit ? <Form className="form-stack" onSubmit={event => updateStep(event, step)} busy={action.busy}>
            <Field label="Estado del paso" name="estado" defaultValue={ownerForm ? step.estado === 'pendiente' ? 'en_curso' : step.estado : 'completado'}>{label(statusOptions)}</Field>
            <Field label="Documento de evidencia" name="documento_id" defaultValue={step.documento_id || ''}><option value="">Sin documento</option>{docs.map(document => <option value={document.id} key={document.id}>{document.nombre}</option>)}</Field>
            <Field label="Enlace de evidencia" name="evidencia_url" type="url" maxLength={2000} defaultValue={step.evidencia_url || ''} />
            <TextArea label="Nota o evidencia textual" name="evidencia_texto" maxLength={3000} defaultValue={step.evidencia_texto || ''} />
            <TextArea label="Justificación para marcar No aplica" name="justificacion" maxLength={3000} defaultValue={step.justificacion || ''} />
            {canManage && <TextArea label="Observación para corrección" name="observacion_revision" maxLength={3000} defaultValue={step.observacion_revision || ''} />}
            <button className="button secondary">Guardar paso</button>
          </Form> : <p>La ruta está disponible en modo consulta para integrantes sin permisos de edición.</p>}
        </details>;
      })}
    </div> : <p>{route?.requiere_revision ? 'La clasificación está pendiente de confirmación.' : 'La ruta se habilitará al confirmar la clasificación.'}</p>}
  </Panel>;
}

function StageForm({ projectId, folder, canManage, docs, onChanged }) {
  const action = useAction();
  if (!canManage) return <Panel title="Etapa institucional"><Badge>{stages.find(([value]) => value === folder.etapa)?.[1] || folder.etapa}</Badge><p>El docente y el asesor responsable actualizan la etapa institucional.</p></Panel>;
  async function save(event) {
    event.preventDefault();
    const values = formValues(event);
    const result = await action.run(async () => (await api.put(`/portal/incubadora/proyectos/${projectId}/etapa`, {
      ...values, version: folder.version, evidencia_documento_id: values.evidencia_documento_id || null,
    })).data, 'Etapa institucional actualizada.');
    if (result) onChanged?.();
  }
  return <Panel title="Etapa institucional">
    {message(null, action)}
    <p>Etapa actual: <Badge>{stages.find(([value]) => value === folder.etapa)?.[1] || folder.etapa}</Badge></p>
    <Form className="form-stack" onSubmit={save} busy={action.busy}>
      <Field label="Siguiente etapa" name="etapa" required><option value="">Selecciona una etapa</option>{label(stages)}</Field>
      <TextArea label="Justificación del cambio o salto" name="motivo" required maxLength={3000} />
      <Field label="Evidencia documental del cambio" name="evidencia_documento_id"><option value="">Sin documento</option>{docs.map(document => <option key={document.id} value={document.id}>{document.nombre}</option>)}</Field>
      <Field label="Enlace de evidencia" name="evidencia_url" type="url" maxLength={2000} />
      <button className="button">Guardar etapa</button>
    </Form>
  </Panel>;
}

export function TaskBoard({ projectId, folder, ownerId, advisorId, canManage, onChanged }) {
  const { data, user } = usePortal();
  const remote = useRemote(`/portal/incubadora/proyectos/${projectId}/tareas`), action = useAction();
  const docs = (data.documents || []).filter(document => document.proyecto_id === projectId);
  async function createTask(event) {
    event.preventDefault();
    const values = formValues(event), form = event.currentTarget;
    const result = await action.run(async () => (await api.post(`/portal/incubadora/proyectos/${projectId}/tareas/${uid()}`, {
      ...values,
      version: folder.version,
      responsable_id: values.responsable_id,
      fecha_objetivo: values.fecha_objetivo,
      obligatoria: form.elements.obligatoria.checked,
      atencion_id: null,
    })).data, 'Tarea asignada.');
    if (result) { remote.reload(); onChanged?.(); }
  }
  return <Panel title="Tareas y evidencias">
    {message(remote, action)}
    {canManage && <Form className="form-stack" onSubmit={createTask} busy={action.busy}>
      <h3>Asignar una tarea</h3>
      <Field label="Tarea" name="titulo" required maxLength={180} />
      <TextArea label="Descripción" name="descripcion" maxLength={3000} />
      <Field label="Responsable" name="responsable_id" required defaultValue={ownerId}><option value="">Selecciona responsable</option>{data.users.filter(person => person.id === ownerId || person.id === advisorId || person.rol === 'admin' || data.members?.some(member => member.proyecto_id === projectId && member.usuario_id === person.id)).map(person => <option value={person.id} key={person.id}>{person.nombre}</option>)}</Field>
      <div className="form-grid"><Field label="Fecha objetivo" name="fecha_objetivo" type="date" min={today()} required /><Field label="Evidencia esperada" name="evidencia_esperada" required maxLength={1000} /></div>
      <label className="checkbox-label"><input type="checkbox" name="obligatoria" defaultChecked />Tarea obligatoria para el cierre</label>
      <button className="button">Asignar tarea</button>
    </Form>}
    {remote.loading ? <Skeleton /> : <div className="route-steps">
      {remote.data?.length ? remote.data.map(task => <details className="workflow-step" key={task.id}>
        <summary>{task.titulo} · {taskStates[task.estado]} · vence {task.fecha_objetivo}</summary>
        <p>{task.descripcion || 'Sin descripción'} · Responsable: {data.users.find(person => person.id === task.responsable_id)?.nombre || task.responsable_id}</p>
        <p><strong>Evidencia esperada:</strong> {task.evidencia_esperada}{task.obligatoria && ' · Obligatoria'}</p>
        {canManage && !['completada', 'cancelada'].includes(task.estado) && <Form className="form-stack" onSubmit={async event => {
          event.preventDefault(); const values = formValues(event);
          const result = await action.run(async () => (await api.put(`/portal/incubadora/tareas/${task.id}`, { version: task.version, estado: values.estado, motivo_cancelacion: values.motivo_cancelacion })).data);
          if (result) { remote.reload(); onChanged?.(); }
        }}>
          <Field label="Estado" name="estado" defaultValue={task.estado}>{label([['pendiente', 'Pendiente'], ['en_proceso', 'En proceso'], ['cancelada', 'Cancelar tarea']])}</Field>
          <TextArea label="Motivo de cancelación" name="motivo_cancelacion" maxLength={3000} />
          <button className="button secondary">Actualizar tarea</button>
        </Form>}
        {!canManage && task.responsable_id === user?.id && !['completada', 'cancelada'].includes(task.estado) && <Form className="form-stack" onSubmit={async event => {
          event.preventDefault(); const values = formValues(event);
          const result = await action.run(async () => (await api.post(`/portal/incubadora/tareas/${task.id}/evidencias/${uid()}`, {
            documento_id: values.documento_id || null, enlace: values.enlace, nota: values.nota,
          })).data, 'Evidencia enviada para revisión.');
          if (result) { remote.reload(); onChanged?.(); }
        }}>
          <Field label="Archivo del expediente" name="documento_id"><option value="">Sin archivo</option>{docs.map(document => <option value={document.id} key={document.id}>{document.nombre}</option>)}</Field>
          <Field label="Enlace" name="enlace" type="url" maxLength={2000} />
          <TextArea label="Nota o evidencia" name="nota" maxLength={3000} />
          <button className="button secondary">Enviar evidencia</button>
        </Form>}
        {task.evidencias?.length > 0 && <Table headings={['Enviada', 'Estado', 'Observación', 'Revisión']} empty={false}>{task.evidencias.map(evidence => <tr key={evidence.id}><td>{evidence.creado_en?.slice(0, 10)}</td><td>{evidence.estado}</td><td>{evidence.comentario_revision || '—'}{evidence.documento_id && ` · ${docs.find(document => document.id === evidence.documento_id)?.nombre || 'Archivo'}`}{evidence.enlace && <a href={evidence.enlace} target="_blank" rel="noopener noreferrer">Abrir enlace</a>}</td><td>{canManage && evidence.estado === 'pendiente' ? <Form className="form-stack" onSubmit={async event => {
          event.preventDefault(); const values = formValues(event);
          const result = await action.run(async () => (await api.put(`/portal/incubadora/evidencias/${evidence.id}/revision`, { version: evidence.version, estado: values.estado, comentario: values.comentario })).data);
          if (result) { remote.reload(); onChanged?.(); }
        }}>
          <Field label="Decisión" name="estado">{label([['aprobada', 'Aprobar'], ['correccion_solicitada', 'Pedir corrección'], ['rechazada', 'Rechazar']])}</Field>
          <TextArea label="Comentario" name="comentario" maxLength={3000} />
          <button className="button secondary">Guardar revisión</button>
        </Form> : evidence.revisado_por ? `Revisó: ${data.users.find(person => person.id === evidence.revisado_por)?.nombre || 'asesor'}` : 'Pendiente'}</td></tr>)}</Table>}
      </details>) : <p>No hay tareas asignadas.</p>}
    </div>}
  </Panel>;
}

export function ReferralBoard({ projectId, attentions, referrals, onChanged }) {
  const { data } = usePortal();
  const action = useAction();
  const docs = (data.documents || []).filter(document => document.proyecto_id === projectId);
  const availableAttentions = attentions.filter(item => item.tipo === 'canalizacion' && !referrals.some(referral => referral.atencion_id === item.id));
  const dueDate = (date, offset) => {
    const result = new Date(`${date}T12:00:00`);
    result.setDate(result.getDate() + offset);
    return result.toISOString().slice(0, 10);
  };
  async function create(event) {
    event.preventDefault();
    const values = formValues(event);
    const result = await action.run(async () => (await api.put(`/portal/incubadora/proyectos/${projectId}/canalizaciones/${uid()}`, {
      ...values,
      version: 0,
      documento_id: values.documento_id || null,
      estado: 'abierta',
    })).data, 'Canalización registrada y tarea de seguimiento creada.');
    if (result) onChanged?.();
  }
  return <Panel title="Canalizaciones especializadas">
    {message(null, action)}
    {referrals.map(referral => <ReferralItem key={referral.id} referral={referral} projectId={projectId} docs={docs} action={action} onChanged={onChanged} dueDate={dueDate} />)}
    {!referrals.length && <p>No hay canalizaciones registradas.</p>}
    {availableAttentions.length ? <Form className="form-stack" onSubmit={create} busy={action.busy}>
      <h3>Registrar una canalización</h3>
      <Field label="Atención vinculada" name="atencion_id" required><option value="">Selecciona una atención de canalización</option>{availableAttentions.map(item => <option value={item.id} key={item.id}>{item.fecha} · {item.actividad}</option>)}</Field>
      <div className="form-grid"><Field label="Persona u organización de destino" name="destino" required maxLength={300} /><Field label="Tipo de necesidad" name="tipo_necesidad" required maxLength={120} /></div>
      <TextArea label="Motivo" name="motivo" required maxLength={3000} />
      <div className="form-grid"><Field label="Fecha de canalización" name="fecha" type="date" required max={today()} defaultValue={today()} /><Field label="Fecha objetivo para regresar" name="fecha_objetivo" type="date" min={today()} required defaultValue={dueDate(today(), 14)} /></div>
      <TextArea label="Información que debe llevar" name="informacion_requerida" required maxLength={3000} />
      <TextArea label="Resultado esperado" name="resultado_esperado" required maxLength={3000} />
      <TextArea label="Siguiente acción al regresar" name="siguiente_accion" required maxLength={3000} />
      <Field label="Documento de apoyo" name="documento_id"><option value="">Sin documento</option>{docs.map(document => <option value={document.id} key={document.id}>{document.nombre}</option>)}</Field>
      <Field label="Enlace de apoyo" name="evidencia_url" type="url" maxLength={2000} />
      <button className="button">Crear canalización y recordatorio</button>
    </Form> : <p>Para crear una canalización, registra primero una atención de tipo “Canalización” y asigna una próxima acción.</p>}
  </Panel>;
}

function ReferralItem({ referral, projectId, docs, action, onChanged, dueDate }) {
  const [state, setState] = useState('abierta');
  useEffect(() => setState(referral.estado), [referral.estado]);
  async function save(event) {
    event.preventDefault();
    const values = formValues(event);
    const result = await action.run(async () => (await api.put(`/portal/incubadora/proyectos/${projectId}/canalizaciones/${referral.id}`, {
      ...values,
      version: referral.version,
      atencion_id: referral.atencion_id,
      documento_id: values.documento_id || null,
    })).data, 'Canalización actualizada.');
    if (result) onChanged?.();
  }
  return <details className="workflow-step">
    <summary>{referral.destino} · {referral.estado} · {referral.fecha_objetivo || 'Fecha objetivo pendiente'}</summary>
    <p>{referral.tipo_necesidad || 'Necesidad sin clasificar'} · {referral.motivo}</p>
    {referral.estado === 'abierta' && <Form className="form-stack" onSubmit={save} busy={action.busy}>
      <Field label="Estado de canalización" name="estado" value={state} onChange={event => setState(event.target.value)}>{label([['abierta', 'Abierta / editar'], ['cerrada', 'Cerrar con resultado'], ['cancelada', 'Cancelar']])}</Field>
      <div className="form-grid"><Field label="Destino" name="destino" required maxLength={300} defaultValue={referral.destino} /><Field label="Tipo de necesidad" name="tipo_necesidad" required maxLength={120} defaultValue={referral.tipo_necesidad} /></div>
      <TextArea label="Motivo" name="motivo" required maxLength={3000} defaultValue={referral.motivo} />
      <div className="form-grid"><Field label="Fecha de canalización" name="fecha" type="date" required max={today()} defaultValue={referral.fecha || today()} /><Field label="Fecha objetivo para regresar" name="fecha_objetivo" type="date" min={state === 'abierta' ? today() : undefined} required defaultValue={referral.fecha_objetivo || dueDate(today(), 14)} /></div>
      <TextArea label="Información que debe llevar" name="informacion_requerida" required maxLength={3000} defaultValue={referral.informacion_requerida} />
      <TextArea label="Resultado esperado" name="resultado_esperado" required maxLength={3000} defaultValue={referral.resultado_esperado} />
      <TextArea label="Siguiente acción al regresar" name="siguiente_accion" required maxLength={3000} defaultValue={referral.siguiente_accion} />
      <Field label="Documento de apoyo" name="documento_id" defaultValue={referral.documento_id || ''}><option value="">Sin documento</option>{docs.map(document => <option value={document.id} key={document.id}>{document.nombre}</option>)}</Field>
      <Field label="Enlace de apoyo" name="evidencia_url" type="url" maxLength={2000} defaultValue={referral.evidencia_url || ''} />
      {state === 'cerrada' && <TextArea label="Resultado de la canalización" name="resultado" required maxLength={3000} defaultValue={referral.resultado || ''} />}
      {state === 'cancelada' && <TextArea label="Motivo de cancelación" name="motivo_cancelacion" required maxLength={3000} />}
      <button className="button secondary">Guardar cambios</button>
    </Form>}
    {referral.estado !== 'abierta' && <p>Resultado: {referral.resultado || referral.motivo_cancelacion || '—'}</p>}
  </details>;
}

export function NotificationList() {
  const remote = useRemote('/portal/incubadora/notificaciones?solo_no_leidas=true&limit=20'), action = useAction();
  return <Panel title={`Notificaciones${remote.data?.no_leidas ? ` (${remote.data.no_leidas} sin leer)` : ''}`}>
    {message(remote, action)}
    {remote.loading ? <Skeleton /> : !remote.data?.items?.length ? <p>No hay notificaciones pendientes.</p> : <ul>{remote.data.items.map(item => <li key={item.id}>
      {item.mensaje} <small>{item.creada_en?.slice(0, 16)}</small>
      <button className="text-button" onClick={async () => {
        if (await action.run(async () => (await api.put(`/portal/incubadora/notificaciones/${item.id}`, { leida: true })).data)) remote.reload();
      }}>Marcar leída</button>
    </li>)}</ul>}
  </Panel>;
}

export function IncubationDashboard() {
  const { base, role } = usePortalRoute();
  const { data } = usePortal();
  const [filters, setFilters] = useState('?vista=semana');
  const remote = useRemote(`/portal/incubadora/dashboard${filters}`);
  const choices = [
    ['semana', 'Esta semana'], ['hoy', 'Hoy'], ['vencidos', 'Revisiones vencidas'],
    ['inactivos', 'Inactivos'], ['todos', 'Todos'],
  ];
  return <div className="incubation-workspace">
    <Panel title="Dashboard de seguimiento docente">
      {message(remote)}
      <Form className="filters" onSubmit={event => {
        event.preventDefault();
        const values = formValues(event);
        const query = new URLSearchParams(Object.entries(values).filter(([, value]) => value));
        setFilters(`?${query}`);
      }}>
        <Field label="Vista" name="vista" defaultValue="semana">{label(choices)}</Field>
        <Field label="Tipo de proyecto" name="tipo_proyecto"><option value="">Todos</option>{label([['normal', 'Normal'], ['base_tecnologica', 'Base tecnológica']])}</Field>
        <Field label="Etapa" name="etapa"><option value="">Todas</option>{label(stages)}</Field>
        <Field label="Estado" name="estado"><option value="">Todos</option>{label([['activo', 'Activo'], ['en_seguimiento', 'En seguimiento'], ['pausado', 'Pausado'], ['concluido', 'Concluido'], ['formalizado', 'Formalizado']])}</Field>
        {role === 'admin' && <Field label="Asesor asignado" name="asesor_id"><option value="">Todos</option>{data.users.filter(person => person.perfil === 'asesor').map(person => <option value={person.id} key={person.id}>{person.nombre}</option>)}</Field>}
        <Field label="Revisión desde" name="desde" type="date" />
        <Field label="Revisión hasta" name="hasta" type="date" />
        <button className="button">Filtrar</button>
      </Form>
      {remote.loading ? <Skeleton /> : remote.data && <>
        <p>Proyectos: {remote.data.resumen.proyectos} · Revisiones hoy: {remote.data.resumen.revisiones_hoy} · Tareas atrasadas: {remote.data.resumen.tareas_atrasadas} · Canalizaciones abiertas: {remote.data.resumen.canalizaciones_abiertas} · Evidencias pendientes: {remote.data.resumen.evidencias_pendientes} · Sin actividad: {remote.data.resumen.sin_actividad}</p>
        <Table headings={['Proyecto', 'Tipo', 'Etapa', 'Revisión', 'Tareas atrasadas', 'Canalizaciones', 'Evidencias', 'Acción']} empty={!remote.data.items.length}>
          {remote.data.items.map(item => {
            const href = role === 'admin' ? `${base}/seguimiento/${item.proyecto_id}` : `${base}/asesoria/${item.proyecto_id}`;
            return <tr key={item.proyecto_id}><td>{item.nombre}</td><td>{item.tipo_proyecto || 'Pendiente'}</td><td>{stages.find(([key]) => key === item.etapa)?.[1] || item.etapa}</td><td>{item.proxima_revision || 'Por acordar'}</td><td>{item.tareas_vencidas}</td><td>{item.canalizaciones_abiertas}</td><td>{item.evidencias_pendientes}</td><td><Link to={href}>Abrir expediente</Link></td></tr>;
          })}
        </Table>
      </>}
    </Panel>
    <NotificationList />
  </div>;
}

export function IncubationReports() {
  const [filters, setFilters] = useState('');
  const remote = useRemote(`/portal/incubadora/reportes${filters}`);
  const stats = remote.data;
  const rows = stats ? [
    ['Proyectos', stats.proyectos],
    ...Object.entries(stats.clasificacion).map(([type, count]) => [`Clasificación: ${type}`, count]),
    ...Object.entries(stats.semaforo_calculadora).map(([signal, count]) => [`Semáforo económico: ${signal}`, count]),
    ...Object.entries(stats.tareas).map(([state, count]) => [`Tareas: ${state}`, count]),
    ['Tareas completadas (%)', stats.porcentaje_tareas_completadas],
    ...Object.entries(stats.canalizaciones.por_tipo_y_estado).map(([type, count]) => [`Canalizaciones: ${type}`, count]),
    ['Promedio de resolución de canalizaciones (días)', stats.canalizaciones.tiempo_resolucion_promedio_dias ?? '—'],
    ...Object.entries(stats.llegada_a_etapa).map(([stage, count]) => [`Proyectos actualmente en ${stage}`, count]),
    ...Object.entries(stats.tiempo_promedio_por_etapa_dias).map(([stage, days]) => [`Tiempo registrado en ${stage} (días)`, days]),
    ...Object.entries(stats.validacion_tecnica).map(([step, count]) => [`Validación tecnológica: ${step}`, count]),
  ] : [];
  return <Panel title="Informes de la ruta emprendedora">
    {message(remote)}
    <Form className="filters" onSubmit={event => {
      event.preventDefault();
      const values = formValues(event);
      setFilters(`?${new URLSearchParams(Object.entries(values).filter(([, value]) => value))}`);
    }}>
      <Field label="Proyectos creados desde" name="desde" type="date" />
      <Field label="Proyectos creados hasta" name="hasta" type="date" />
      <button className="button">Aplicar periodo</button>
    </Form>
    {stats?.aviso && <p className="helper">{stats.aviso}</p>}
    <button className="button secondary" disabled={!rows.length} onClick={() => exportCSV('informe-ruta-emprendedora.csv', ['Indicador', 'Valor'], rows)}>Exportar informe CSV</button>
    {remote.loading ? <Skeleton /> : <Table headings={['Indicador', 'Valor']} empty={!rows.length}>{rows.map(([name, value]) => <tr key={name}><td>{name}</td><td>{value}</td></tr>)}</Table>}
  </Panel>;
}

export function RouteCatalogAdmin() {
  const remote = useRemote('/portal/incubadora/rutas/catalogo');
  const action = useAction();
  const [selected, setSelected] = useState(null);
  const rows = remote.data || [];
  async function save(event) {
    event.preventDefault();
    const form = event.currentTarget, values = formValues(event);
    const key = values.clave.trim().toUpperCase();
    const result = await action.run(async () => (await api.put(`/portal/incubadora/rutas/catalogo/${encodeURIComponent(key)}`, {
      version: selected?.version || 0,
      ruta: values.ruta,
      titulo: values.titulo,
      contenido: values.contenido,
      criterio_salida: values.criterio_salida,
      orden: Number(values.orden),
      obligatorio: form.elements.obligatorio.checked,
      activo: form.elements.activo.checked,
    })).data, 'Paso de ruta guardado.');
    if (result) { setSelected(result); remote.reload(); }
  }
  return <Panel title="Catálogo de pasos y rutas">
    {message(remote, action)}
    {remote.loading ? <Skeleton /> : <Table headings={['Clave', 'Ruta', 'Paso', 'Orden', 'Estado', 'Acción']} empty={!rows.length}>
      {rows.map(step => <tr key={step.clave}><td>{step.clave}</td><td>{step.ruta}</td><td>{step.titulo}</td><td>{step.orden}</td><td>{step.activo ? 'Activo' : 'Inactivo'}</td><td><button className="text-button" onClick={() => setSelected(step)}>Editar</button></td></tr>)}
    </Table>}
    <Form key={`${selected?.clave || 'nuevo'}:${selected?.version || 0}`} className="form-stack" onSubmit={save} busy={action.busy}>
      <h3>{selected ? `Editar ${selected.clave}` : 'Agregar paso'}</h3>
      <Field label="Clave única (hasta 12 caracteres)" name="clave" required maxLength={12} pattern="[A-Za-z0-9_]+" defaultValue={selected?.clave || ''} readOnly={Boolean(selected)} />
      <Field label="Ruta" name="ruta" defaultValue={selected?.ruta || 'normal'}>{label([['normal', 'Normal'], ['tecnologica', 'Tecnológica'], ['comun', 'Formalización común']])}</Field>
      <Field label="Título" name="titulo" required maxLength={180} defaultValue={selected?.titulo || ''} />
      <TextArea label="Contenido e instrucciones" name="contenido" required maxLength={3000} defaultValue={selected?.contenido || ''} />
      <TextArea label="Criterio de salida" name="criterio_salida" required maxLength={3000} defaultValue={selected?.criterio_salida || ''} />
      <Field label="Orden" name="orden" type="number" min="1" max="1000" step="1" required defaultValue={selected?.orden || 1} />
      <label className="checkbox-label"><input type="checkbox" name="obligatorio" defaultChecked={selected?.obligatorio ?? true} />Obligatorio para avanzar</label>
      <label className="checkbox-label"><input type="checkbox" name="activo" defaultChecked={selected?.activo ?? true} />Activo (desactivar conserva el historial)</label>
      <div className="row"><button className="button">Guardar paso</button>{selected && <button type="button" className="button secondary" onClick={() => setSelected(null)}>Nuevo paso</button>}</div>
    </Form>
  </Panel>;
}
