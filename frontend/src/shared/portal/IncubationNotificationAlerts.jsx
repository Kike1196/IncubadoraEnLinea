import { useEffect, useRef, useState } from 'react';
import api from '../api/client.js';
import { Modal } from './ui.jsx';
import { usePortal } from './PortalContext.jsx';

const importantTypes = new Set([
  'clasificacion_pendiente',
  'clasificacion_confirmada',
  'evidencia_pendiente',
  'evidencia_ruta',
  'correccion_ruta',
  'tarea_asignada',
  'tarea_proxima',
  'tarea_vencida',
  'revision_evidencia',
  'revision_proxima',
  'proyecto_inactivo',
  'cambio_etapa',
  'canalizacion_creada',
  'canalizacion_resuelta',
]);

const titles = {
  clasificacion_pendiente: 'Clasificación por revisar',
  clasificacion_confirmada: 'Ruta emprendedora disponible',
  evidencia_pendiente: 'Evidencia pendiente de revisión',
  evidencia_ruta: 'Evidencia enviada para revisión',
  correccion_ruta: 'Corrección requerida en la ruta',
  tarea_asignada: 'Tarea asignada',
  tarea_proxima: 'Tarea próxima a vencer',
  tarea_vencida: 'Tarea vencida',
  revision_evidencia: 'Resultado de revisión de evidencia',
  revision_proxima: 'Revisión próxima',
  proyecto_inactivo: 'Proyecto sin actividad',
  cambio_etapa: 'Cambio de etapa',
  canalizacion_creada: 'Canalización creada',
  canalizacion_resuelta: 'Canalización actualizada',
};

function readSeen(key) {
  try {
    const stored = JSON.parse(sessionStorage.getItem(key) || '[]');
    return new Set(Array.isArray(stored) ? stored.filter(id => typeof id === 'string') : []);
  } catch {
    return new Set();
  }
}

function remember(key, ids) {
  try {
    sessionStorage.setItem(key, JSON.stringify([...ids].slice(-500)));
  } catch {
    return false;
  }
  return true;
}

export default function IncubationNotificationAlerts({ preview = false }) {
  const { user, loading, busy } = usePortal();
  const [alerts, setAlerts] = useState([]);
  const [error, setError] = useState('');
  const [markingId, setMarkingId] = useState(null);
  const seen = useRef({ key: '', ids: new Set() });
  const alertsRef = useRef(alerts);
  const busyRef = useRef(busy);
  alertsRef.current = alerts;
  busyRef.current = busy;

  useEffect(() => {
    if (preview || !user?.id || loading) {
      setAlerts([]);
      setError('');
      return undefined;
    }

    const key = `incubation-important-notifications:${user.id}`;
    seen.current = { key, ids: readSeen(key) };
    let active = true;
    let requestInFlight = false;

    async function load() {
      const activeElement = document.activeElement;
      const editing = activeElement instanceof HTMLElement
        && activeElement.matches('input, textarea, select');
      if (requestInFlight || busyRef.current || alertsRef.current.length || editing
        || document.visibilityState !== 'visible'
        || document.querySelector('dialog[open], form[data-unsaved="true"]')) return;

      requestInFlight = true;
      try {
        const { data } = await api.get('/portal/incubadora/notificaciones?solo_no_leidas=true&limit=100');
        if (!active) return;
        const unseen = data.items.filter(item => importantTypes.has(item.tipo) && !seen.current.ids.has(item.id));
        let storageError = false;
        if (unseen.length) {
          const batch = unseen.slice(0, 5);
          batch.forEach(item => seen.current.ids.add(item.id));
          storageError = !remember(key, seen.current.ids);
          alertsRef.current = batch;
          setAlerts(batch);
        }
        setError(storageError ? 'El navegador no pudo guardar los avisos vistos; podrían volver a aparecer en esta sesión.' : '');
      } catch {
        if (active) setError('No se pudieron consultar los avisos importantes. Intenta actualizar los datos.');
      } finally {
        requestInFlight = false;
      }
    }

    load();
    const interval = window.setInterval(load, 30000);
    window.addEventListener('focus', load);
    return () => {
      active = false;
      window.clearInterval(interval);
      window.removeEventListener('focus', load);
    };
  }, [loading, preview, user?.id]);

  async function markAsRead(id) {
    setMarkingId(id);
    try {
      await api.put(`/portal/incubadora/notificaciones/${id}`, { leida: true });
      setAlerts(current => {
        const remaining = current.filter(item => item.id !== id);
        alertsRef.current = remaining;
        return remaining;
      });
    } catch {
      setError('No se pudo marcar el aviso como leído. Inténtalo de nuevo.');
    } finally {
      setMarkingId(null);
    }
  }

  function dismiss() {
    setAlerts([]);
    alertsRef.current = [];
  }

  return <>
    {error && <p className="error notification-alert-error" role="alert">{error}</p>}
    {alerts.length > 0 && <Modal
      title={alerts.length === 1 ? 'Aviso importante' : `${alerts.length} avisos importantes`}
      onClose={dismiss}
    >
      <p>Hay procesos de Incubadora que requieren atención. Estos avisos también están disponibles en el centro de notificaciones.</p>
      <ol className="important-notification-list">
        {alerts.map(item => <li className="important-notification-item" key={item.id}>
          <strong>{titles[item.tipo] || 'Ruta emprendedora'}</strong>
          <p>{item.mensaje}</p>
          <small>{item.creada_en?.slice(0, 16)}</small>
          <button type="button" className="text-button" disabled={markingId === item.id} onClick={() => markAsRead(item.id)}>
            {markingId === item.id ? 'Guardando…' : 'Marcar como leída'}
          </button>
        </li>)}
      </ol>
      <div className="important-notification-footer">
        <button type="button" className="button secondary" onClick={dismiss}>Entendido</button>
      </div>
    </Modal>}
  </>;
}
