# Documentos, anexos e imágenes

## Almacenamiento y permisos

El backend guarda el contenido en columnas PostgreSQL `LargeBinary`; no usa
S3 ni archivos locales persistentes. Los bytes se escriben en la misma
transacción SQLAlchemy que sus metadatos: un rollback descarta ambos cambios.
Los listados seleccionan metadatos y aplazan la lectura de `LargeBinary` hasta
una descarga autorizada.

Los documentos de proyecto admiten PDF, DOC y DOCX de hasta 5 MB. El
propietario, sus integrantes y coordinación conservan los permisos actuales.
Cada envío queda pendiente de revisión; las correcciones crean una versión
nueva y mantienen el historial y la descarga de la anterior.

Los anexos del registro inicial admiten PDF, PNG y JPG de hasta 2 MB cada uno
y 20 MB por registro. Se guardan en `anexos_registro_inicial`, identificados
por registro y clave de requisito. Solo el solicitante propietario y
coordinación pueden consultarlos. Los nuevos anexos se conservan al editar
otros campos; reemplazar o retirar un requisito modifica el anexo dentro de
la transacción del formulario.

Las imágenes editoriales se verifican y convierten a WebP, con un máximo de
cinco por publicación o evento. Se sirven públicamente solo cuando el
contenido asociado está publicado y vigente. La retirada elimina contenido y
metadatos en la misma transacción; las respuestas conservan los encabezados
de caché y seguridad existentes.

Los documentos de convocatoria y de equipos InnovaTec también se almacenan
en PostgreSQL. Se mantienen las reglas de revisión, reemplazo, acceso público
a convocatorias publicadas y permisos de administración y equipos.

## Compatibilidad histórica

La migración `a8c21f5d903e` convierte los anexos Base64 válidos de
`registros_iniciales.archivos` en filas normalizadas y deja en el JSON solo
metadatos. Si encuentra contenido Base64 malformado, un nombre o tipo no
compatible, o un archivo fuera del límite, aborta sin modificar esa
información; primero debe revisarse el registro en una copia de la base.
Su reversión reconstruye el JSON Base64 antes de retirar la tabla.

Los registros que solo guardan referencias a objetos externos conservan esas
referencias y sus metadatos, pero sus bytes aún no se han transferido. Mientras
`contenido` sea nulo, la descarga responde `410 Gone`; la aplicación no intenta
conectarse a AWS. La migración de estos archivos es un requisito previo al
despliegue: exporta los objetos junto con su relación bucket/clave y verifica
conteos, tamaños y hashes antes de importarlos. Esto incluye documentos de
proyecto, imágenes editoriales, archivos InnovaTec y referencias externas que
permanezcan en el JSON histórico de registros iniciales.

## Render y Neon

Configura en Render `DATABASE_URL` con la URL directa o pooled de Neon
incluyendo TLS (`sslmode=require`) y `JWT_SECRET`. No añadas certificados RDS
ni variables AWS. Render ejecuta `python production_start.py migrate` como
comando de predespliegue; el proceso web solo inicia Uvicorn. `/health`
comprueba la conexión PostgreSQL y responde 503 si la base no está disponible.

Antes del despliegue:

1. Toma y verifica un respaldo de Neon; no uses la base real para pruebas de
   migración.
2. Ejecuta las migraciones y pruebas contra una base PostgreSQL local
   desechable.
3. Antes del corte, exporta e importa los objetos externos históricos a una
   copia aislada de PostgreSQL. Compara cada referencia, tamaño y hash; no
   despliegues mientras haya descargas históricas pendientes de importación.
4. Aplica la migración en el entorno de producción como una tarea separada y
   despliega el servicio web después de que finalice correctamente.

Nunca registres la URL de base de datos, tokens ni contenido de archivos.
