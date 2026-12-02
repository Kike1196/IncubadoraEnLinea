
# Enlaces Institucionales ITS

Conectando ideas, generando oportunidades. Portal de Incubadora de Empresas, InnovaTec, Vinculación y Eventos del Instituto Tecnológico de Saltillo.

## Descripción

Las coordinadoras de la incubadora gestionaban el seguimiento de estudiantes y proyectos de forma manual: recibían correos con información en PDF, imprimían documentos y no contaban con un sistema centralizado. Este proyecto sistematiza ese flujo mediante una plataforma web con roles:

- **Coordinación (administración):** panel de seguimiento, reportes exportables, gestión de documentos y comunicación con emprendedores.
- **Emprendedores:** registro, envío de documentos, descarga de formatos y constancias, y seguimiento de su estatus.
- **Externos:** consulta de eventos, pagos de prueba y solicitud de ingreso.

## Estado del proyecto

El rediseño institucional conserva las rutas, la API, la autenticación, los roles y la base de datos existentes. Incluye InnovaTec, Incubadora, encuestas, difusión y vinculación, perfiles complementarios, asesoría asignada, auditoría y SEO. Las funciones que requieren contenido institucional aprobado conservan sus pendientes explícitos.

La arquitectura objetivo es Render con PostgreSQL en Neon. El despliegue no se ha
realizado; no hay una URL pública disponible.

Más información en la [guía de administración](docs/GUIA_ADMINISTRACION_ENLACES.md).

### Diseño institucional

- Tokens de diseño únicos en `frontend/src/shared/design/tokens.css`; los colores anteriores se resuelven mediante aliases, sin cambiar selectores que otros módulos utilizan.
- Marca completa en `BrandImage.jsx`, con WebP/JPEG, texto alternativo institucional y despeje proporcional. El encabezado usa `InstitutionalBrand.jsx`: recorte exacto más texto HTML, de 72/56 px, símbolo de 48/40 px y margen compacto aprobado. No se muestran escudos separados junto a la nueva marca.
- Fuentes autoalojadas Cormorant Garamond y Montserrat, con licencias en `frontend/public/fonts` y `font-display: swap`.
- Menús por perfil: se conservan el orden y las rutas actuales. Difusión queda bajo Gestionar noticias, Inactivos bajo Seguimiento e Indicadores bajo Reportes. Encuestas, Catálogo y Gestión InnovaTec se añaden solo a Coordinación. El destino interno de InnovaTecNM se conserva hasta recibir una URL externa oficial.

## Stack tecnológico

| Capa                       | Tecnología                                                                  |
| -------------------------- | ---------------------------------------------------------------------------- |
| Backend                    | FastAPI (Python)                                                             |
| Base de datos / archivos   | PostgreSQL (Neon en producción; documentos en columnas `LargeBinary`)       |
| ORM / Migraciones          | SQLAlchemy + Alembic                                                         |
| Autenticación             | JWT (python-jose) + bcrypt (passlib)                                         |
| Almacenamiento de archivos | PostgreSQL (`LargeBinary`)                                                   |
| Frontend                   | React + Vite + Tailwind CSS                                                  |
| Gráficas                  | Recharts                                                                     |
| Generación de Excel       | pandas / openpyxl                                                            |
| Generación de PDF         | WeasyPrint / ReportLab                                                       |
| Pagos                      | Stripe / Mercado Pago (sandbox); Quentli como opción institucional a futuro |
| Hosting                    | Render (servicio web con Docker)                                             |
| Frontend en producción    | Compilación Vite servida por el mismo servicio; API bajo `/api`           |

## Estructura del proyecto

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── modules/
│   │   │   ├── autenticacion/
│   │   │   ├── coordinacion/
│   │   │   ├── estudiantes/
│   │   │   ├── externos/
│   │   │   └── compartido/
│   │   ├── models/            # Entidades comunes a los actores
│   │   ├── schemas/           # Validación de datos
│   │   ├── auth/              # JWT y autorización
│   │   ├── database.py
│   │   └── config.py
│   ├── alembic/
│   └── tests/
├── frontend/
│   ├── src/
│   │   ├── App.jsx            # Composición de rutas
│   │   ├── modules/
│   │   │   ├── autenticacion/
│   │   │   ├── coordinacion/
│   │   │   ├── estudiantes/
│   │   │   ├── externos/
│   │   │   ├── innovacion/
│   │   │   └── publico/
│   │   └── shared/            # API, portal y procesos entre actores
│   └── scripts/               # Verificación de interfaces
├── docs/
│   ├── modulos-por-actor.md
│   ├── uso-local.md
│   ├── modelo-de-datos.md
│   └── datos-demo.md
├── Dockerfile.production
└── docker-compose.yml
```

Consulta [la organización por actores](docs/modulos-por-actor.md) para conocer las responsabilidades, las dependencias compartidas y dónde agregar funciones.

## Instalación y ejecución local

El portal autenticado guarda los módulos en PostgreSQL. Consulta [la guía de uso local](docs/uso-local.md) para iniciar los servicios, cargar cuentas de muestra y recorrer los flujos. Las vistas previas son independientes y los pagos locales son de prueba, sin cobros reales.

### Requisitos previos

- Python 3.11 o superior
- Node.js 18 o superior
- PostgreSQL 15 o superior (o Docker)

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Edita .env con tus credenciales locales

alembic upgrade head        # Aplica migraciones
uvicorn app.main:app --reload
```

Backend en `http://localhost:8000`, con documentación automática en `http://localhost:8000/docs`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend en `http://localhost:5173`. En local, la API usa por defecto
`http://localhost:8000`; define `VITE_API_URL` en `frontend/.env` solo si el
backend escucha en otra dirección.

## Ejecución con Docker (recomendado)

En lugar de instalar Python, Node y PostgreSQL localmente, puedes levantar todo con Docker Compose.

```bash
# 1. Copia los archivos de ejemplo de variables de entorno
cp .env.example .env
cp backend/.env.example backend/.env

# 2. Levanta PostgreSQL, ejecuta la migración separada y luego inicia los servicios
docker compose up --build
```

- Backend: `http://localhost:8000` (documentación en `/docs`)
- Frontend: `http://localhost:5173`
- PostgreSQL en Docker: `127.0.0.1:5433` desde Windows o VS Code; usuario y contraseña provienen de `.env`. Entre contenedores se usa `db:5432`.

### Comandos útiles

```bash
docker compose down                     # Apaga los servicios
docker compose down -v                  # Apaga y borra el volumen de la base de datos (reinicio total)
docker compose logs -f backend          # Ver los registros del backend en vivo
docker compose exec backend bash        # Abrir una terminal en el contenedor del backend
docker compose exec db psql -U incubadora_user -d incubadora_db  # Abrir psql directamente
```

El `Dockerfile` del frontend tiene dos etapas: `dev` (usada por `docker-compose.yml`, con recarga en caliente) y `production` (compilación optimizada). Para producción, la imagen completa se construye con `Dockerfile.production`.

El servicio `migrate` termina antes de iniciar el backend.

## Despliegue

La arquitectura prevista usa Render para el backend y Neon para PostgreSQL. Un
solo servicio web servirá la API y el frontend compilado. El despliegue no se ha
realizado y estas instrucciones no implican que exista una instancia activa.

| Componente                             | Servicio                                                           |
| -------------------------------------- | ------------------------------------------------------------------ |
| Aplicación (API y frontend compilado) | Render (servicio web con Docker, usando `Dockerfile.production`) |
| Base de datos                          | Neon (PostgreSQL administrado)                                     |
| Almacenamiento de documentos           | Neon PostgreSQL (`LargeBinary`)                                   |

### Cómo funciona

- Render construye la imagen con `Dockerfile.production`. El frontend se compila con `VITE_API_URL=/api`, por lo que la API y la interfaz comparten dominio.
- Render ejecuta `python production_start.py migrate` como comando de predespliegue, separado del inicio de FastAPI.
- El contenedor escucha en el puerto asignado por Render y `/health` comprueba la conexión a PostgreSQL.
- No hay variables de bootstrap administrativo implementadas en el backend. Conserva la cuenta de coordinación existente o define su alta mediante un procedimiento operativo aprobado antes de usar una base nueva.

### Pasos para desplegar

1. **Crear la base de datos en Neon.** Crea un proyecto y copia la cadena de conexión. Neon exige SSL, por lo que debe incluir `?sslmode=require`.
2. **Crear el servicio web en Render.** Conecta el repositorio, elige el entorno Docker y apunta a `Dockerfile.production`.
3. **Configurar las variables de entorno** en el panel de Render (ver la sección siguiente).
4. **Archivos históricos.** Antes del corte, exporta e importa a PostgreSQL los objetos que solo existan en almacenamiento externo. Valida referencias, conteos, tamaños y hashes; no publiques la aplicación mientras queden documentos históricos sin contenido local.
5. **Desplegar.** Render ejecuta primero el comando de predespliegue; el proceso web no modifica el esquema al arrancar. Usa un plan que admita ese comando o ejecuta la misma migración como tarea separada antes de publicar la aplicación.

## Variables de entorno

### Backend (`.env` en local; panel de Environment en Render)

```
DATABASE_URL=postgresql://usuario:contraseña@localhost:5432/incubadora
JWT_SECRET=
JWT_ALGORITHM=HS256
JWT_EXPIRATION_MINUTES=30
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
STRIPE_SECRET_KEY=
```

En producción:

- `DATABASE_URL` es la cadena de conexión de Neon, con `sslmode=require`.
- `JWT_SECRET` y `DATABASE_URL` se guardan únicamente como variables secretas de Render; no se copia la URL a logs.
- `JWT_SECRET` debe ser una cadena larga y aleatoria.
- `CORS_ORIGINS` es la URL pública del servicio en Render.
- `STRIPE_SECRET_KEY` solo se define si se habilitan pagos.

### Frontend

En producción, la compilación Docker define `VITE_API_URL=/api` para compartir
el origen con FastAPI. No se requiere configuración frontend en Render ni se
deben incluir secretos en el cliente.

> Nunca subas el archivo `.env` real al repositorio. Está incluido en `.gitignore`. En producción, define los secretos solo en el panel de Render.

## Pruebas

```bash
npm test --prefix frontend
npm run build --prefix frontend
```

La suite de Python se ejecuta contra una instancia aislada de PostgreSQL. Las pruebas de migración y `LargeBinary` rechazan SQLite y deben usar una base PostgreSQL local desechable.

La verificación reproducible de diseño y formularios en Chrome se ejecuta con `./scripts/verify-design-local.ps1` (requiere Docker y Chrome; puerto local 8091). Crea su propia red y base de datos con cuentas sintéticas, conserva capturas en `.local/design-test-*` y elimina los recursos temporales al terminar. La opción `-SkipBuild` reutiliza la imagen local ya construida. No usa servicios externos ni datos de producción.

Lint, formatter y typecheck no están configurados, por lo que no se declaran aprobados.

## Roles y permisos

| Rol                      | Permisos                                                                                  |
| ------------------------ | ----------------------------------------------------------------------------------------- |
| Coordinación (admin)    | Acceso total: gestión de emprendedores, proyectos, documentos, reportes y configuración |
| Emprendedor (estudiante) | Registro propio, envío y descarga de sus documentos, consulta de su estatus              |
| Externo                  | Eventos, pagos de prueba y solicitud de ingreso                                           |

## Hoja de ruta

- [X] Modelo de datos y migraciones
- [X] Autenticación y autorización por rol
- [X] Gestión de usuarios, proyectos y seguimiento con PostgreSQL
- [X] Módulo de documentos con revisión y almacenamiento configurable
- [X] Reportes exportables a CSV para Excel
- [X] Constancias PDF de eventos con asistencia verificada por coordinación (sin firmas ni sellos institucionales)
- [X] Panel y reportes para coordinación
- [X] Portada institucional con logotipos oficiales ITS y TecNM
- [X] Boletín público de noticias, avisos, convocatorias y eventos vigentes, con gestión desde coordinación
- [X] Galerías de imágenes y flyers en noticias y eventos, con ampliación y descripción accesible
- [ ] Despliegue en Render con PostgreSQL en Neon (pendiente de configurar secretos y validar la base de producción)

Consulta [documentos y anexos privados](docs/documentos.md) para los permisos, almacenamiento PostgreSQL y compatibilidad histórica.

## Licencia

Proyecto académico de Residencia Profesional, Tecnológico Nacional de México campus Saltillo. [Definir la licencia de uso con la institución.]

## Autores

José Enrique Vázquez García, Carlos Gabriel Vázquez Vélez  y Mariana Nahomi Reyes Esparza.
