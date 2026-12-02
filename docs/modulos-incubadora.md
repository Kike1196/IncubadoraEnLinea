# Modulos de Incubadora

## Alcance verificado

Las rutas autenticadas utilizan la API y PostgreSQL. La aplicacion publica
no expone rutas de vista previa. El boletin se administra desde coordinacion;
ver [gestion del boletin](boletin.md).

| Modulo | Operaciones | Comprobacion |
|---|---|---|
| Usuarios y roles | Alta, edicion, acceso por rol, proteccion de cuenta propia y cuentas con historial | HTTP; no se permite degradar a un coordinador con tutorias confirmadas |
| Eventos e inscripciones | Catalogo, alta, edicion, desactivacion, reserva gratuita y cancelacion | HTTP; concurrencia por el ultimo lugar, permisos, precio y cupo |
| Tutorias | Disponibilidad propia, reserva, cancelacion, conclusion e historial | HTTP; bloqueo de solapamientos, horarios vencidos y coordinadores no disponibles |
| Seguimiento | Proyectos, integrantes, avances, tareas, estatus y comentarios | HTTP; aislamiento entre proyectos y persistencia |
| Ruta emprendedora | Calculadora económica versionada, clasificación revisable, rutas por tipo, etapas, tareas y evidencias, canalizaciones, dashboard e informes | HTTP; permisos por propietario, asesor asignado y coordinación; concurrencia por versión |
| Registros y solicitudes | Borrador, anexos, revision, correcciones, aprobacion y conversion de externo a emprendedor | HTTP; descarga Word y permisos de revision |
| Reportes | Proyectos, emprendedores, avances, estadisticas y exportacion CSV | Datos de la API y renderizado; cuenta integrantes y especialidades fuera del catalogo inicial |
| Pagos | Consulta de movimientos y comprobantes de prueba | Pruebas locales de pago simulado y reembolso; los cobros reales siguen deshabilitados |
| Innovación | Borrador, edición, envío a revisión, observaciones, correcciones, aprobación/rechazo, etapas y exportación CSV | HTTP; propiedad, duplicados, estados desactualizados, historial y avance Local → Regional → Nacional |
| Asistencia y constancias | Confirmación/corrección de asistencia y descarga PDF por participante o coordinación | HTTP; no se emiten sin asistencia ni para otro participante; revisión visual de nombres largos |

No se afirma que exista una pasarela de pagos real. Hace falta elegir y configurar
un proveedor, validar su notificacion de pago y conciliacion antes de habilitar cobros.

## Reglas de uso

- Los horarios de eventos y tutorias corresponden a `America/Mexico_City`,
  independientemente de la zona del servidor o del navegador.
- No se puede reservar una tutoria ni inscribirse en un evento que ya comenzo.
- Cada coordinador administra sus propios bloques de disponibilidad. La agenda
  general permite a coordinacion consultar y resolver sesiones.
- Las tutorias canceladas liberan el horario; su historial impide borrar el bloque.
- Al rechazar una solicitud con registro de origen, coordinacion debe indicar el
  motivo. El registro vuelve a Correcciones solicitadas, conserva su historial y
  permite modificar respuestas. Se requiere una nueva aprobacion del registro
  antes de reenviar la solicitud; al aceptarla se crea un solo proyecto.
- Las vistas sin formularios ni ventanas abiertas se actualizan cada 30 segundos
  mientras la pestaña esta visible. El boton Actualizar datos permite consultar
  manualmente. No es una conexion de notificaciones en tiempo real.
- El inicio muestra actividades futuras y tutorias cuya hora final no ha pasado.
- La baja de una cuenta con un registro inicial conserva su historial y devuelve
  un error explicativo, igual que las demas relaciones del portal.
- Innovación admite cambios del emprendedor únicamente en Borrador o Correcciones
  solicitadas. El envío bloquea la edición hasta que coordinación solicite ajustes.
  Coordinación revisa las propuestas enviadas y debe indicar observaciones al
  solicitar correcciones o rechazar. Las propuestas aprobadas avanzan una etapa
  a la vez. La participación oficial sigue sujeta a la convocatoria institucional.
- Coordinación confirma o corrige asistencia desde Eventos → Inscripciones después
  de iniciar el evento. La inscripción debe estar confirmada. El participante
  descarga su constancia desde Mis inscripciones; coordinación también puede
  descargarla. La constancia incluye nombre, actividad, fecha, modalidad y folio,
  sin firmas ni sellos institucionales. Una corrección de asistencia impide nuevas
  descargas; no puede invalidar copias descargadas previamente.
- Una inscripción con asistencia confirmada no se cancela ni elimina. Primero
  coordinación debe corregir la asistencia si fue registrada por error.
- La ruta emprendedora conserva el diagnóstico y su historial de versiones. La
  clasificación requiere revisión de coordinación antes de generar la ruta
  correspondiente; los pasos comunes se agregan a la ruta específica.
- Las tareas asignadas registran fecha objetivo y evidencia esperada. El
  responsable adjunta evidencia, y coordinación o el asesor autorizado la
  revisa; el cierre del proyecto respeta los pasos obligatorios pendientes.
- Los cambios de etapa requieren motivo y control de versión. Las rutas de
  formalización, pausa y reactivación conservan el historial del expediente.
- Las canalizaciones tienen ciclo de vida, responsable y seguimiento. Las
  notificaciones se guardan en el portal y se marcan como leídas ahí. Los avisos
  prioritarios aparecen agrupados en una ventana modal una vez por sesión; al
  cerrar, siguen pendientes en la sección de notificaciones. No se envían
  correos ni notificaciones push automáticamente.
- El dashboard y los informes respetan el alcance de acceso del usuario. La
  descarga de informes PDF requiere autorización de coordinación.

## Verificacion reproducible

```powershell
docker compose up --build
docker compose exec -T backend python -m unittest discover -s tests -v
docker compose exec -T frontend npm test
docker compose exec -T frontend npm run build
```

La tarea Compose `migrate` aplica el esquema antes de iniciar la API. Las pruebas
HTTP crean y eliminan bases PostgreSQL temporales; deben ejecutarse únicamente
contra una instancia local desechable con permiso `CREATE DATABASE`, nunca contra
Neon de producción.

Los informes de Fase A–F y los resultados de despliegues de octubre de 2026 son
registros históricos de la infraestructura anterior. No prueban el despliegue
Render + Neon ni la versión actual. El antiguo verificador de AWS fue retirado.
