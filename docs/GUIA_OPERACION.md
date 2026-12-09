# Guía operativa (Etapa 13)

Guía práctica para operar CruciWord sin costo extra, sin llamadas a APIs externas de IA en runtime y sin agregar cobros/pasarelas en el código.

## 1) Revisar sugerencias de packs (ruta privada)

La encuesta de portada guarda respuestas en la tabla `pack_feedback` (vía `POST /api/feedback`). La revisión se hace por una ruta privada **no enlazada** en la app:

- Endpoint: `GET /api/admin/pack-feedback`
- Protección: variable de entorno `ADMIN_FEEDBACK_KEY`
- Forma de acceso (una de estas):
  - Header: `X-Admin-Key: <tu-clave>`
  - Query: `?key=<tu-clave>` (útil para guardar en favoritos)
- Comportamiento de seguridad: si falta la clave en el servidor o la clave enviada no coincide, responde `404` (no confirma la existencia de la ruta).
- Respuesta: HTML simple (`noindex,nofollow`, `Cache-Control: no-store`) con resumen Sí/No y las últimas respuestas (fecha UTC, nivel, pack, sugerencia).

### Cómo usarlo

1. Definir `ADMIN_FEEDBACK_KEY` en el entorno del servidor (o en `.env` local). Usar una clave larga y privada.
2. Abrir en navegador:
   - Local: `http://localhost:8000/api/admin/pack-feedback?key=<tu-clave>`
   - Producción: `https://<tu-dominio>/api/admin/pack-feedback?key=<tu-clave>`
3. Guardar esa URL en marcadores/favoritos del navegador (acceso rápido). Tratar el marcador como secreto.
4. Alternativa más discreta (no queda en URL): usar el header `X-Admin-Key` con una herramienta local (por ejemplo `curl`/cliente HTTP) contra la misma ruta.

Notas:
- No conviene poner la clave en el frontend ni en enlaces públicos.
- La página muestra hasta 200 respuestas recientes; para análisis histórico mayor se puede consultar la BD.

## 2) Configurar y probar el aviso diario por correo

Script: `scripts/notify_daily_feedback.py`

Qué hace:
- Carga `.env` (si existe) y lee la BD.
- Cuenta respuestas de `pack_feedback` de las **últimas 24 horas (UTC)**.
- Si hay **0** respuestas: sale en silencio (código 0), no envía correo.
- Si hay respuestas: envía un resumen por SMTP (total, Sí/No y sugerencias con texto).
- Si hay respuestas pero faltan variables SMTP/destino: termina con error claro (`Falta la variable de entorno ...`).

Variables de entorno requeridas para envío:
- `SMTP_HOST`
- `SMTP_PORT` (por defecto `587` si no se define)
- `SMTP_USER`
- `SMTP_PASSWORD`
- `FEEDBACK_NOTIFY_TO` (correo destinatario)

### Prueba manual

1. Configurar las variables en `.env` o en el entorno (sin hardcodearlas en código).
2. Ejecutar desde la raíz del proyecto:
   - `python scripts/notify_daily_feedback.py`
3. Resultado esperado:
   - Sin respuestas en 24h: no imprime nada y no envía correo.
   - Con respuestas: envía correo con asunto `CruciWord: X sugerencias nuevas de vocabulario` e imprime un JSON `{"sent": true, "total": X}`.

Recomendación de prueba segura: probar primero en un entorno con datos de prueba o forzar una respuesta nueva desde la app local y luego ejecutar el script.

### Programarlo una vez al día

Ejecutar el script 1 vez por día en el servidor/PC que tenga acceso a la BD y a las variables SMTP.

**Windows (Programador de tareas / Task Scheduler)**
- Acción: iniciar programa `python`
- Argumentos: `scripts/notify_daily_feedback.py`
- Directorio inicial: carpeta raíz del proyecto
- Desencadenador: diario (hora fija)
- Configurar las variables de entorno en el contexto de la tarea (o usar un `.env` en la raíz del proyecto).

**Linux (cron)**
- Ejemplo (09:00 todos los días):
  - `0 9 * * * cd /ruta/al/proyecto && /ruta/a/python scripts/notify_daily_feedback.py >> /ruta/al/proyecto/feedback_notify.log 2>&1`

Notas operativas:
- El script evita spam cuando no hay novedades (0 respuestas = silencio).
- Mantener credenciales SMTP solo en variables de entorno.

## 3) Instalación PWA (navegador/celular)

CruciWord incluye manifest + service worker y un botón discreto de instalación en la portada (`Instalar app`) que solo aparece cuando el navegador lo permite.

### Cómo funciona

1. Abrir la app en un navegador compatible.
2. Si el navegador dispara `beforeinstallprompt`, la app muestra el botón `Instalar app`.
3. Al tocarlo, se muestra el prompt nativo del navegador.
4. Si la persona acepta, la app se instala y el botón se oculta.

### Qué esperar si no aparece el prompt/botón

Es normal en varios casos:
- La app ya está instalada (o está abierta en modo standalone).
- El navegador no soporta `beforeinstallprompt` (común en iOS/Safari).
- El navegador aún no considera cumplidos los criterios de instalación en ese momento.

Qué hacer en esos casos:
- **Android/Chrome:** usar el menú del navegador → “Instalar app” / “Agregar a pantalla principal”.
- **iPhone/iPad (Safari):** botón Compartir → “Agregar a pantalla de inicio”.
- Verificar conexión HTTPS/localhost y que el sitio cargue correctamente.

No se fuerza una instalación falsa: si el navegador no ofrece prompt, se usa la opción manual del navegador.

## 4) Estado actual de aulas/alumnos (código) y criterio de topes

### Qué existe hoy (implementado)

Backend (FastAPI + BD):
- Crear aula docente (`POST /api/classrooms`) con código de unión generado automáticamente.
- Listar aulas (`GET /api/classrooms`): docente/admin ve aulas que gestiona (admin global), estudiante ve aulas donde está matriculado.
- Unirse por código (`POST /api/classrooms/join`) con normalización del código (trim + mayúsculas).
- Ver detalle de aula (`GET /api/classrooms/{id}`) para admin, docente dueño o alumno matriculado.
- Actualizar aula (`PATCH /api/classrooms/{id}`): nombre, descripción, estado, regenerar código.
- Listar aulas matriculadas (`GET /api/classrooms/enrolled`).
- Asignar/quitar/listar listas de palabras del aula (`/api/classrooms/{id}/lists`).
- Ver progreso agregado del aula (`/api/classrooms/{id}/progress`) sin exponer datos individuales.

Validaciones/límites ya aplicados en código:
- `name`: 1 a 120 caracteres.
- `description`: hasta 500 caracteres.
- `join_code`: único, normalizado, con reintentos ante colisión (`MAX_CODE_ATTEMPTS`) y `409` si se agotan.
- Join idempotente: repetir la unión no duplica la matrícula.
- Solo se puede unir a aulas `active`; aula archivada no aparece por defecto y no acepta join.
- Permisos por rol/propiedad (RBAC): docente/admin gestionan; alumno solo accede a sus aulas; forastero recibe `404`.
- Asignación de listas: deduplica IDs, IDs vacíos rechazan (`422`), lista inexistente/ajena rechaza (`404`).
- Progreso de aula: agregados suaves (conteos/promedios), no punitivo y sin detalle individual.

### Qué falta / no está implementado todavía

- No hay tope técnico en código para cantidad de aulas por docente.
- No hay tope técnico en código para cantidad de alumnos por aula.
- No hay endpoint para quitar alumno de un aula o para que el alumno se “desvincule”.
- No hay flujo de invitación más allá del código de aula.
- No hay cobros, planes pagos ni pasarelas de pago integradas (y no se deben agregar ahora).
- La UI de aulas existe de forma parcial/operativa básica; la gestión completa puede requerir endpoints/manual operativo.

### Topes de referencia (criterio futuro, sin bloquear hoy)

Para cuidar operación y soporte en etapa piloto (sin imponer bloqueo automático todavía):
- Referencia sugerida: **hasta 5 aulas por docente**.
- Referencia sugerida: **hasta 10 alumnos por aula**.

Cómo usar este criterio por ahora:
- Aplicarlo como guía manual/comercial-operativa.
- Si un docente pide más aulas o un grupo mayor (institución/colegio), tratarlo como caso a evaluar manualmente.
- No bloquear el uso actual ni agregar cobros en esta etapa; primero validar demanda real y carga operativa.
