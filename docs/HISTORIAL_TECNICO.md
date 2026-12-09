# 📚 Bitácora e Historial Técnico de CruciWord

Este documento recopila la evolución histórica, las decisiones de arquitectura y el estado de cada etapa completada en el desarrollo de la PWA **CruciWord**.

---

## 🚀 Etapa 1: Infraestructura, Base de Datos y Gobernanza (Noviembre 2026)
- **Estado:** Completada y versionada.
- **Hitos alcanzados:**
  - Definición de gobernanza y stack tecnológico estricto en `AGENTS.md`.
  - Especificación formal de Historias de Usuario (`HU-01` a `HU-09`) y Requerimientos No Funcionales en `REQUIREMENTS.md`.
  - Configuración de la persistencia relacional con PostgreSQL (Neon) y SQLAlchemy.
  - Ejecución exitosa de la migración inicial de Alembic (`af5ca72205b3`) contemplando modelos robustos (`Users`, `Classrooms`, `StudentClassrooms`, `Words`, `Puzzles`, `UserProgress`).
  - Validación de calidad con pruebas unitarias en `pytest` (7 tests pasados) y control estático con `Ruff`.
- **Reporte detallado:** [Ver reporte completo de la Etapa 1](./etapa-1-reporte.md)

---

## ⚙️ Etapa 2: Backend, API REST y Gestión de Sesiones (Noviembre 2026)
- **Estado:** Completada y validada integralmente.
- **Entregables completados:**
  - Configuración centralizada y persistencia desacoplada en `app/core/config.py`, `app/db/database.py` y `database.py` (shim), con SQLite local por defecto y Neon opcional vía `.env`.
  - Contratos Pydantic v2 en `app/schemas/` para autenticación, usuarios, crucigramas y aulas.
  - Seguridad JWT Bearer y hash bcrypt en `app/core/security.py` y `app/api/deps.py`, incluyendo el guardián `require_teacher`.
  - Endpoints registrados en `app/main.py`: `/api/auth`, `/api/users`, `/api/puzzles` y `/api/classrooms`.
  - Lógica de negocio sin IA externa en `app/services/puzzle_service.py` y `app/services/classroom_service.py`: evaluación amable de respuestas, insignia de Modo Power sin pistas y códigos de aula de 6 caracteres sin caracteres ambiguos.
  - Modelo de datos y migraciones: `af5ca72205b3` (esquema inicial), `5387d2f3cec0` (`power_badge_earned`) y `cefaaef187b6` (`classrooms.description`).
  - Suite aislada en 7 módulos de prueba (`test_auth.py`, `test_db_database.py`, `test_database_schema.py`, `test_schemas.py`, `test_puzzle_service.py`, `test_puzzles.py` y `test_classrooms.py`) con fixture compartida en `tests/conftest.py`.
- **Decisiones técnicas relevantes:**
  - El campo público `username` se mapea internamente a `users.email`; no se añadió una columna redundante.
  - Se fijó `bcrypt==4.0.1` por la incompatibilidad detectada entre `passlib 1.7.4` y versiones posteriores de bcrypt.
  - `ClassroomResponse.join_code` se mapea desde `Classroom.invite_code` y la unión repetida es idempotente sobre `student_classrooms`.
  - Las respuestas de detalle no exponen soluciones ni respuestas, y el feedback evita cronómetros, bloqueos y mensajes punitivos.
- **Trazabilidad de requerimientos:** cubiertos `HU-01`, `HU-02`, `HU-03`, `HU-05`, `HU-07` y `HU-08`. Quedan para etapas posteriores `HU-06` (test de retención) y `HU-09` (listas personalizadas de palabras).
- **Verificación de cierre (TAREA 6):**
  - `python -m pytest -q`: 58 tests pasados.
  - `python -m ruff check .`: sin advertencias ni errores.
  - `python -m compileall -q .`: compilación correcta; smoke de imports con 13 rutas FastAPI registradas.
  - Alembic: `upgrade head` y `check` sin nuevas operaciones, `downgrade base` correcto y SQL offline generado para PostgreSQL con las tres revisiones.
  - Head técnico vigente: `cefaaef187b6`.

---

## 🧱 Etapa 3: Backend complementario, datos semilla y cierre de HU-06/HU-09 (Noviembre 2026)
- **Estado:** Completada y validada.
- **Entregables completados:**
  - Seed idempotente ejecutable con `python -m app.db.seed`: 25 palabras (5 por nivel A1-C1) y 5 crucigramas base con pistas estáticas y soluciones server-side.
  - Listas personalizadas (`HU-09`) mediante `word_lists` y `word_list_words`, esquemas en `app/schemas/word_list.py` y endpoints en `app/api/routes/word_lists.py`.
  - Test de retención (`HU-06`) en `POST /api/puzzles/{puzzle_id}/retention`, con esquemas en `app/schemas/puzzle.py` y reutilización de `evaluate_progress`.
  - Migración Alembic `c4c813450fd6` con nuevas tablas, columnas de retención y constraints únicos de seed.
- **Decisiones técnicas relevantes:**
  - `WordList` mantiene `Word` desacoplado: las listas solo referencian `word_ids` existentes y no crean palabras nuevas.
  - La lectura está restringida al docente dueño o a estudiantes vinculados al aula; sin acceso se responde `404` para no filtrar datos.
  - La retención es libre y a demanda: no hay time-locks ni validación de semana; registra `retention_score` y `retention_completed_at` sin sobrescribir `score`, `hints_used` ni `power_badge_earned`.
- **Trazabilidad de requerimientos:** cerrados `HU-06` (test de retención) y `HU-09` (listas personalizadas). `HU-04` continúa pendiente en la Etapa 3 de frontend porque corresponde al teclado virtual A-Z.
- **Verificación de cierre:**
  - `python -m pytest -q`: 75 tests pasados.
  - `python -m ruff check .`: sin advertencias ni errores.
  - `python -m compileall -q .`: compilación correcta; smoke de imports con 17 rutas FastAPI registradas.
  - Alembic: `upgrade head`, `check`, `downgrade base` y SQL offline PostgreSQL sin errores; head vigente `c4c813450fd6`.
   - Seed ejecutado dos veces sobre SQLite temporal: 25 palabras y 5 crucigramas insertados, luego 25 y 5 omitidos.

---

## 🎨 Etapa 3 (Frontend): TAREA 1 y TAREA 2 — Estructura Base/PWA y Sistema Cromático (Noviembre 2026)
- **Estado:** Completada y validada.
- **TAREA 1 — Estructura Base Frontend y PWA:**
  - Layout Jinja2 modular en `templates/base.html` con `templates/index.html` y parciales `partials/header.html`, `partials/footer.html` y `partials/theme_switcher.html`; idioma `es`, viewport mobile-first, enlace al manifest, iconos y meta `theme-color`.
  - `app/main.py` registra `Jinja2Templates`, monta `StaticFiles` en `/static`, expone la ruta raíz `/` con el contexto de temas de `app/core/themes.py` y registra el MIME `font/woff2` para que los navegadores carguen la fuente local sin advertencias.
  - Tailwind CSS 3.4.17 integrado sin CDN: `tailwind.config.js` escanea plantillas y JS, `static/css/tailwind-input.css` es la entrada y `npm run build:css` genera `static/css/tailwind.css` autocontenido para uso offline.
  - `static/manifest.json`: nombre `Cruciword`, `display: standalone`, `orientation: any`, `start_url: /`, `scope: /` y colores `#F7EFD9` acordes al tema base; iconos `icon.svg`, `icon-192.png`, `icon-512.png` e `icon-maskable-512.png`.
  - `static/sw.js`: precaché de shell, CSS, JS, fuentes, iconos y manifest; estrategia **Cache-First** para assets estáticos, fallback transparente a la copia cacheada de `/` en navegaciones y paso directo de `/api/` para no inventar respuestas offline; se omite el precaché de datos dinámicos para no simular progreso.
  - `static/js/storage.js` centraliza `localStorage` bajo `cruciword:theme`, `cruciword:progress` y `cruciword:sync-queue`, con API para guardar progreso por crucigrama y encolar/colgar envíos pendientes sin perder datos al quedarse sin red.
  - `static/js/theme-init.js` aplica el tema guardado antes del primer pintado; `static/js/theme.js` conmuta temas sin recargar y sincroniza `aria-pressed` y el `meta[name="theme-color"]`; `static/js/app.js` registra el service worker y muestra un estado de conexión discreto, sin notificaciones persecutorias.
- **TAREA 2 — Sistema Cromático 60-30-10 y Estética Cómic:**
  - Balsamiq Sans 400/700 alojada en `static/fonts/` (latin y latin-ext, WOFF2) con su licencia OFL; `static/css/themes.css` declara los `@font-face` y la aplica a toda la interfaz con groteso amplio y interlineado cómodo para niños y adultos mayores.
  - Tokens por tema en `themes.css`: 60% de fondo cálido (`--cw-bg`), 30% de tarjetas y celdas (`--cw-card`, `--cw-cell: #ffffff` con `--cw-cell-ink: #000000`) y 10% de acento (`--cw-accent`) reservado a foco, palabra activa y aciertos.
  - Tres temas ambientales conmutables en caliente: **Papel Crema** (por defecto, `#F7EFD9`), **Edición Domingo** (`#F0EBE1`) y **Pizarra Nocturna** (`#1C1E1B`, mate); contraste AAA verificado para texto sobre fondo y tarjetas (16.4:1, 14.6:1 y 14.9:1 respectivamente; 21:1 en celdas blancas con tinta negra).
  - Estética de revista de pasatiempos: bordes sólidos de `2px`, sombras duras `3px 3px 0`, bocadillo de pista con cola, títulos en imprenta mayúscula, focos visibles de `3px` y controles de al menos `48px`; se respeta `prefers-reduced-motion`.
  - Sin APIs externas de IA ni CDNs en tiempo de ejecución: pistas, fuentes, iconos y estilos salen del propio servidor; el avance sigue siendo libre y a demanda (modelo Pull).
- **Verificación de cierre:**
  - `python -m pytest -q`: 92 tests pasados (17 nuevos en `tests/test_frontend.py`).
  - `python -m ruff check .`: sin advertencias ni errores; `python -m compileall -q app tests`: correcto.
  - `node --check` sobre los cuatro JS: sintaxis válida.
  - Smoke con `uvicorn` real: `/`, `/static/manifest.json`, CSS de Tailwind y temas, `storage.js`, `sw.js`, `icon.svg` y WOFF2 responden `200`; la fuente se sirve como `font/woff2`.
   - Pendiente para TAREA 3: `HU-04` (teclado virtual A-Z de teclas grandes) y la integración de partidas con el backend.

---

## Etapa 4: Niveles A1-C1, grillas coherentes y verificación instantánea (Noviembre 2026)
- **Estado:** Completada y validada.
- **TAREA 1 — Consolidación de niveles y grillas matemáticamente coherentes:**
  - `app/data/grids.py` centraliza cinco especificaciones puras, una por nivel: A1 `5x5` con `APPLE`/`CAT`, A2 `6x6` con `HOUSE`/`FOOD`/`FRIEND`, B1 `7x7` con `JOURNEY`/`MEMORY`/`MARKET`/`WEATHER`, B2 `11x11` con `ACHIEVEMENT`/`RELIABLE`/`ESTIMATE`/`PERSPECTIVE` y C1 `13x13` con `SOPHISTICATED`/`RESILIENT`/`NUANCE`/`AMBIGUITY`.
  - `build_grid_data()` deriva `grid_size`, `clues`, `placements` y `blocked_cells` desde posiciones explícitas; `validate_grid_data()` rechaza palabras fuera de límites, cruces incompatibles, longitudes inconsistentes y bloqueos que no corresponden a celdas ocupadas.
  - `app/db/seed.py` reutiliza el mismo builder, manteniendo 25 palabras y 5 crucigramas idempotentes; la migración data-only `9f2a6c1d4b70` reemplaza `grid_data` en bases ya sembradas y su `downgrade()` restaura las grillas anteriores.
  - Las pistas y sinónimos salen del banco léxico local; no hay llamadas a IA externa ni generación en tiempo de ejecución.
- **TAREA 2 — Verificación instantánea, feedback y puntuación sin fricción:**
  - `POST /api/puzzles/{puzzle_id}/check` valida letras y palabras en el servidor, sin autenticación ni persistencia, y devuelve estados booleanos por letra; nunca devuelve las soluciones.
  - `static/js/board.js` renderiza la grilla real desde `GET /api/puzzles/{id}`, permite filtrar por A1-C1, enfocar pistas, y verifica cada cambio de `cruciword:boardchange` con un debounce técnico de `120ms` (sin cronómetro visible).
  - `static/css/themes.css` añade esmeralda `--cw-success: #075c43` para aciertos y amarillo `--cw-attention: #f5c518` para letras que necesitan otra mirada, con textos AAA en los tres temas; no hay rojo, penalizaciones ni mensajes de fallo.
  - La mejor marca vive en `cruciword:progress` (`bestScore`) para jugar sin cuenta y se refleja en `UserProgress` al sincronizar; `score`, `is_completed` y `power_badge_earned` nunca retroceden.
  - `static/sw.js` sube a `cruciword-static-v3` y precachea `board.js`; el tablero mantiene fallback server-side en Jinja para lectores sin JS.
- **Verificación de cierre:**
  - `python -m pytest -q`: 121 tests pasados (nuevos `tests/test_grid_specs.py`, contratos `/check`, puntuación personal, contraste AAA y controles de nivel).
  - `python -m ruff check .`: sin advertencias ni errores; `python -m compileall -q app tests`: correcto.
  - `node --check` sobre `board.js`, `api.js` y `keyboard.js`: sintaxis válida.
  - Smoke de Alembic en SQLite temporal: `upgrade head`, `downgrade -1`, `upgrade head` y seed posterior; `placements` presente tras la última subida.

---

## 🎯 Etapa 3 (Frontend): TAREA 3 y TAREA 4 — Maquetación adaptativa, teclado y sincronización PWA (Noviembre 2026)
- **Estado:** Completada y validada.
- **TAREA 3 — Maquetación Fluida y Adaptativa (Mobile-First):**
  - `templates/index.html` incorpora tres parciales nuevos: `partials/game_demo.html` (tablero de práctica y bocadillo de pista activo), `partials/virtual_keyboard.html` (A–Z) y `partials/auth_panel.html` (acceso opcional en la portada, sin diálogos que interrumpan).
  - `static/js/keyboard.js` cierra `HU-04` a nivel de interfaz: 26 teclas grandes en mayúsculas, escritura por toque y simultáneamente por teclado físico (`A-Z`, `Backspace`/`Delete`, flechas, `Home`/`End`); ignora atajos con modificadores y nunca captura teclas dentro de formularios o campos editables.
  - Cada celda y tecla mide al menos `48x48px`; la celda activa se marca con el acento 10% y `aria-current`, con estados anunciados por `role="status"` y mensajes alentadores sin cronómetros.
  - `static/js/audio.js` activa la lectura de pistas solo bajo clic del usuario mediante `SpeechSynthesisUtterance` del navegador (`en-US`, velocidad `0.85` para niños y adultos mayores); alterna `aria-pressed`, guarda la preferencia en `cruciword:clues-audio` y no realiza ninguna llamada de red ni a IA externa.
  - `static/css/themes.css` añade una grilla de teclado de `5` columnas desde 360px, `9` en `sm` y `13` en `lg`, con `min-width:0`, `overflow-wrap`, `[hidden]`, focos visibles y sombras duras; el bocadillo activo usa borde grueso del color de acento sin romper la regla 60-30-10 ni los tres temas ambientales.
- **TAREA 4 — Conexión PWA con Autenticación y Sincronización de Estado:**
  - `static/js/api.js` centraliza `fetch` JSON con cabecera `Authorization: Bearer` cuando hay sesión: `register` (crea cuenta y entra automáticamente con el endpoint existente), `login`, `restoreSession` (`GET /api/users/me`), `loadPuzzles` (`GET /api/puzzles`) y `submitProgress` (`POST /api/puzzles/{id}/progress` con `power_mode_used: false`, `hints_used: 0` y clave `1_across`). El token vive en `cruciword:session` y nunca se registra en consolas ni mensajes.
  - `static/js/storage.js` incorpora `session` y `audio`, reutiliza `cruciword:progress` y `cruciword:sync-queue`. Si no hay red o el token devuelve `401`, la partida se guarda localmente y se encola; al volver la conexión o al entrar, `flushQueue()` drena la cola sin interrumpir al usuario, elimina solo respuestas `2xx` y ante `401` limpia la sesión invitando a entrar de nuevo sin bloquear el juego.
  - `static/js/app.js` dispara la sincronización al arrancar y en el evento `online`; `static/sw.js` sube a `cruciword-static-v2` y precachea `api.js`, `audio.js` y `keyboard.js`, manteniendo `/api/` fuera de la caché para no falsificar respuestas offline.
  - **Decisión de alcance:** no se añadió backend ni un `GET` de progreso porque la Etapa 2 solo expone escritura; el tablero sigue siendo una demo local que no hardcodea soluciones y envía las letras tecleadas al endpoint real para que el servidor evalúe con mensajes amables. La lectura remota de estado y la grilla real con ubicación de pistas quedan para una ampliación futura de la API.
- **Verificación de cierre:**
  - `python -m pytest -q`: 103 tests pasados (11 nuevos en `tests/test_frontend.py`).
  - `python -m ruff check .`: sin advertencias ni errores; `python -m compileall -q app tests`: correcto; Tailwind recompilado sin CDN.
  - `node --check` sobre los siete JS y arnés Node con DOM simulado: la partida offline quedó encolada, se drenó al recuperar red y envió el payload con `Bearer` y `power_mode_used: false`.
  - Smoke con `uvicorn` sobre Base SQLite temporal (borrada al finalizar): `/`, nuevos JS/CSS, `sw.js` y manifest en `200`; `register` `201`, `login` `200`, `GET /api/users/me` `200` y `POST /api/puzzles/1/progress` `200`.
  - El progreso devuelve `completed: false` porque la demo envía una sola palabra mientras el crucigrama semilla espera dos respuestas; el feedback sigue siendo informativo y no punitivo.
  - Trazabilidad: cerrados `HU-04` (teclado A-Z), `HU-01` (acceso opcional) y reforzados `RNF-01`, `RNF-02` y `RNF-03`.

---

## ⚙️ Etapa 2: Backend, API REST y Gestión de Sesiones (Noviembre 2026)
- **Estado:** Completada y validada.
- **Hitos alcanzados:**
  - Arquitectura modular bajo `app/` (`core`, `db`, `schemas`, `api/routes`, `services`).
  - Persistencia dual (SQLite local/testing y Neon PostgreSQL producción) con 3 revisiones de Alembic aplicadas (`af5ca72205b3`, `5387d2f3ec0`, `cefaafef187b`).
  - Seguridad JWT (`PyJWT`) y hashing `bcrypt`, con separación estricta de roles (`require_teacher`).
  - Lógica de validación de crucigramas y otorgamiento automático de insignia **Modo Power** (`hints_used == 0`).
  - Códigos de unión a aulas (`join_code`) de 6 caracteres sin ambigüedad visual (`0, O, 1, I`).
  - Validación completa: **58/58 tests unitarios** en `pytest`, `ruff` sin advertencias y 13 rutas FastAPI registradas.
- **Reporte detallado:** [Ver reporte completo de la Etapa 2](./etapa-2-reporte.md)

---

## ⚙️ Cierre de Pendientes de Backend: HU-06 (Retención) y HU-09 (Listas Personalizadas) (Noviembre 2026)
- **Estado:** Completado y validado.
- **Hitos alcanzados:**
  - Creación de modelos `word_lists` y relación M:N `word_list_words` desacoplados del banco léxico principal.
  - Incorporación de campos de retención (`retention_score`, `retention_completed_at`) en `UserProgress` sin bloqueos de tiempo (*time-locks*).
  - Migración de Alembic aplicada exitosamente (`c4c81345fd6`).
  - Script de datos semilla (`python -m app.db.seed`) idempotente con 25 palabras y 5 crucigramas (niveles A1 a C1).
  - Cobertura de pruebas ampliada a **75 tests unitarios** pasando al 100% con `pytest`, análisis estático limpio con `ruff` y 17 rutas FastAPI operativas.

---

## 🎨 Etapa 3: Interfaz Responsiva Multi-dispositivo y PWA (Noviembre 2026)

- **Estado:** Completada y validada.
- **Resumen Ejecutivo:** Implementación de la Interfaz Responsiva Multi-Dispositivo y PWA de *Cruciword* bajo estrictas directrices de arquitectura: cero llamadas a APIs externas de inteligencia artificial en tiempo de ejecución, diseño inclusivo y accesible (adaptado para niños y adultos mayores con tipografía amigable y alto contraste AAA), filosofía *pull* sin cronómetros punitivos, y soporte para funcionamiento offline mediante Service Worker y persistencia local.
- **Hitos alcanzados:**
  - **Estructura Base Frontend y PWA:**
    - Configuración del layout base modular en plantillas con Tailwind CSS compilado localmente.
    - Implementación del manifiesto (`static/manifest.json`) configurado en modo *standalone* con íconos limpios y la paleta cromática del proyecto.
    - Creación del Service Worker (`static/sw.js`) con estrategia *Cache-First* para assets estáticos y funcionamiento offline transparente.
    - Módulo `static/js/storage.js` para la persistencia local de preferencias de tema, estado de partidas y cola de sincronización.
  - **Sistema Cromático (60-30-10), Tipografía e Identidad Visual:**
    - Integración local de la tipografía gratuita y accesible Balsamiq Sans (`static/fonts/`), garantizando una lectura óptima y una estética de revista de pasatiempos.
    - Definición en `static/css/themes.css` de tres temas ambientales conmutables en tiempo real (*Papel Crema*, *Edición Domingo* y *Pizarra Nocturna*) aplicando la regla cromática 60-30-10, bordes sólidos de 2px y sombras duras (`3px 3px 0px #1E293B`).
  - **Maquetación Adaptativa y Ergonomía Táctil (Mobile-First):**
    - Diseño fluido sin desbordamientos horizontales desde 360px (móviles) hasta pantallas de escritorio.
    - Áreas táctiles garantizadas $\ge 48\text{px}$ tanto en celdas como en botones interactivos.
  - **Conectividad y Sincronización Base:**
    - Implementación del cliente `static/js/api.js` preparado para interactuar con los endpoints de autenticación y sincronización de estado del backend.
    - Mecanismo de reintento en segundo plano (`flushQueue` en `storage.js`) para manejar el estado de partidas de forma resiliente ante cortes de conectividad.
- **Validación de Calidad:**
  - Verificación estática y compilación de assets limpios.
  - Pruebas de compatibilidad responsiva en maquetación fluida.


---

## Anexo Técnico — Etapa 4: Motor de Crucigrama, Teclado Virtual y Validación Pull (CruciWord)

**Fecha:** 28 de noviembre de 2026  
**Estado:** Completado, verificado y confirmado en control de versiones (`main`)  
**Alcance:** Implementación integral del núcleo interactivo en frontend, interfaz táctil inclusiva, validación bajo demanda y matriz de calidad.

---

### 1. Arquitectura Modular y Motor de Grilla (`static/js/grid-engine.js` & `navigation.js`)
- **Normalización y Renderizado:** Estructuración del contrato de datos proveniente de FastAPI (`grid_size`, `blocked_cells`, `clues`, `placements`) hacia una grilla responsiva basada en CSS Grid.
- **Navegación Inteligente:**
  - Soporte para selección directa por clic o toque y alternancia automática de dirección (horizontal/vertical) en celdas de intersección.
  - Desplazamiento continuo con auto-avance al escribir, retroceso inteligente con `Backspace`/`Delete` y recorrido por teclado direccional (`ArrowUp`, `ArrowDown`, `ArrowLeft`, `ArrowRight`, `Home`, `End`).
  - Salto automático de celdas bloqueadas y delimitación estricta dentro de los bordes del tablero.

### 2. Interfaz Táctil Inclusiva y Soporte Físico (`static/js/keyboard.js` & `virtual_keyboard.html`)
- **Teclado Virtual QWERTY (`templates/partials/virtual_keyboard.html`):**
  - Disposición de 26 letras en filas QWERTY más botones de acción dedicada (borrado, cambio de dirección `⇄` y comprobación `✓`).
  - Áreas interactivas con dimensiones mínimas accesibles de `48px × 48px`, `touch-action: manipulation` y atributo `inputmode="none"` en las celdas para evitar el despliegue intrusivo del teclado nativo en dispositivos móviles.
  - Reglas de respaldo (*fallback*) definidas directamente en `static/css/themes.css` para eliminar dependencias de compilación en tiempo de ejecución.
- **Interoperabilidad con Teclado Físico:**
  - Captura acotada de `Tab` y `Space` exclusivamente cuando el foco reside dentro de una celda jugable del tablero (`[data-board-grid]`), preservando la navegación nativa accesible en el resto de la página.
  - Listener único en `keydown` que evita duplicación de eventos al combinar entradas táctiles y físicas.

### 3. Validación Instantánea "Pull" y Paleta Accesible (`static/js/board.js` & `themes.css`)
- **Flujo Sin Fricción:**
  - Eliminación completa de temporizadores automáticos (`debounce` y `setTimeout`). La petición `POST /api/puzzles/{id}/check` se dispara únicamente a demanda del usuario al accionar el botón `✓` (`CruciBoard.checkNow()`).
  - Limpieza sincrónica del estado visual (`clearFeedback()`) al modificar una letra, manteniendo las celdas acertadas editables para permitir correcciones libres.
- **Psicología del Color sin Penalización (Estándar WCAG AAA):**
  - **Acierto (`cw-cell--correct`):** Verde salvia suave (`#D1FAE5`) con texto de alto contraste (`#064E3B`, ratio `8.57:1`).
  - **Para revisar (`cw-cell--review`):** Ámbar cálido (`#FEF3C7`) con texto oscuro (`#78350F`, ratio `8.15:1`), aplicado únicamente sobre palabras con letras ingresadas.
  - Ausencia total de tonos rojos punitivos, cronómetros o límites de intentos.

### 4. Calidad, Pruebas Automatizadas y PWA
- **Suite de Verificación (149 tests aprobados):**
  - Cobertura unitaria y de integración distribuida en `test_grid_engine.py`, `test_grid_navigation.py`, `test_virtual_keyboard.py`, `test_instant_check.py` y la matriz de validación `test_stage4_matrix.py` (intersecciones, bordes, eventos sin duplicación, contraste AAA y *smoke test* de arranque).
  - Validación estática aprobada mediante `pytest`, `ruff check .`, `compileall` y `node --check` sobre todos los módulos JavaScript.
- **Service Worker (`static/sw.js`):** Actualización de la caché estática a `cruciword-static-v6` incluyendo los cuatro módulos principales del motor.
- **Control de Versiones:** Consolidación de todos los artefactos en un commit limpio bajo el mensaje `feat(cruciword): completar Etapa 4 - motor, navegacion, teclado virtual y validacion Pull`[cite: 3, 4, 8, 9, 10, 13].

---

## 🛡️ Etapa 5: Validación de Calidad, Pruebas y Gobernanza (Noviembre 2026)
- **Estado:** Completada y validada.
- **Fecha de cierre:** 29 de noviembre de 2026.
- **Alcance:** Cierre formal de calidad de la arquitectura frontend local-first, la política de audio local seguro, el cálculo de logro amable, la persistencia offline y la gobernanza de contratos sin APIs externas de IA en tiempo de ejecución.

### Arquitectura y servicios validados
- `static/js/localSpeechService.js` continúa siendo el único propietario del acceso a `window.speechSynthesis` y `SpeechSynthesisUtterance`. La síntesis solo se ejecuta desde gestos explícitos de usuario en `static/js/audio.js` y `static/js/postGameSummary.js`; la carga de módulos, el estado `DOMContentLoaded`, el modo idle y las preferencias persistidas no emiten voz.
- `static/js/ambientAudioService.js` continúa siendo el único propietario de `AudioContext`/`webkitAudioContext` y de los nodos WebAudio. El estado silenciado es el predeterminado bajo la clave `cruciword_audio_muted`, impide crear contextos, ganancias, osciladores o ejecutar `resume()` y, cuando se activa el silencio, lleva la ganancia maestra a `0`.
- `static/js/ambientAudioControls.js` solo consulta y sincroniza el estado del servicio durante la carga; `setMuted()` y `unlock()` ocurren únicamente desde el click del interruptor. La interfaz permanece deshabilitada cuando WebAudio no está disponible.
- `static/js/achievementCalculator.js` conserva el contrato positivo de `100` puntos por palabra, `-5` por pista, piso mínimo `70` y normalización de valores inválidos a cero. El total nunca puede ser inferior a `70 × palabras_correctas` y los mensajes siguen siendo alentadores.
- `static/js/progressSyncService.js` conserva `cruciword_progress_v1` con `puzzleId`, `eventId`, `updatedAt`, `achievementScore`, `learnedWords`, `hintMetrics`, `answers`, `hintsByWord`, `backendPayload`, `syncState`, `synced`, `syncedAt`, `lastError` y `queueItemId`. La deduplicación es por `puzzleId`, la cola se reutiliza y no se crean registros ni requests duplicados.
- `static/js/api.js` delega el guardado en `CruciProgressSync.syncCompletion()` y mantiene `CruciApi.flushQueue()` únicamente como mecanismo de respaldo. `static/js/app.js` reintenta al cargar y al recuperar conexión. El contrato de red sigue siendo el `POST /api/puzzles/{puzzle_id}/progress` existente; no se añadió un `PATCH`, ni cambios backend, ni idempotencia falsificada en servidor.
- `static/sw.js` mantiene la caché estática `cruciword-static-v9`, precarga los módulos nuevos y preserva el paso directo de `/api/` para no inventar respuestas offline.

### Decisiones de contrato y gobernanza
- No se permite ninguna llamada a APIs de IA, CDNs, fuentes externas, audio remoto ni servicios de síntesis en red durante la ejecución.
- La validación sigue siendo Pull y a demanda: no hay cronómetros, bloqueos temporales ni castigos por errores.
- El banco léxico y los crucigramas permanecen desacoplados; el progreso local no modifica contratos de dominio ni soluciones del servidor.
- La concurrencia se modela de forma determinista con `Promise.all` y dos instancias del servicio compartiendo `localStorage`; no se usan hilos reales ni temporizadores que hagan la suite no reproducible.
- El historial se mantiene en formato append-only: no se reescriben secciones anteriores, aunque algunas versiones antiguas del service worker queden como registro histórico.

### Suite de verificación y trazabilidad
- Se añadió `tests/test_audio_policy_contract.py` con mocks estrictos de `speechSynthesis`, `SpeechSynthesisUtterance`, `AudioContext`, `createGain`, `createOscillator`, `resume`, `connect`, `start` y `stop`, además de bloqueo de `fetch`, `XMLHttpRequest`, `WebSocket`, `EventSource`, `sendBeacon`, `new Audio`, `decodeAudioData` y URLs externas.
- Se añadió `tests/test_ambient_audio_controls.py` y se reforzaron `tests/test_local_speech_service.py`, `tests/test_clue_speech_integration.py`, `tests/test_ambient_audio_service.py`, `tests/test_post_game_summary.py` y `tests/test_instant_check.py` para probar click-only, silencio absoluto y ausencia de nodos sonoros reales.
- Se reforzó `tests/test_achievement_calculator.py` con límites exactos del piso, valores extremos e inválidos, suma total y mensajes no punitivos.
- Se añadió `tests/test_progress_concurrency.py` para duplicados por `puzzleId`, dos pestañas simuladas, reintentos, storage corrupto, fallo de `setItem`, cardinalidad de cola y unicidad de requests.
- Trazabilidad de requerimientos: cubiertos `HU-01`, `HU-05`, `RNF-01`, `RNF-02` y `RNF-03` en su dimensión de accesibilidad, audio local, resiliencia offline y gobernanza de datos.

### Verificación de cierre
- `python -m pytest -q -W error`: 222 tests pasados, sin errores ni advertencias.
- `python -m ruff check .`: sin advertencias ni errores.
- `python -m compileall -q .`: compilación correcta.
- `node --check`: correcto sobre todos los archivos de `static/js/*.js`, `static/sw.js` y `tailwind.config.js`.
- **Resultado:** Etapa 5 cerrada, estable y apta para el estado final de gobernanza de calidad.

---

Informe Histórico-Técnico: Desarrollo e Implementación de la Etapa 5 en CruciWord
Proyecto: CruciWord (Aplicación web estática para aprendizaje de vocabulario en inglés)

Arquitectura: JavaScript vainilla (frontend) y FastAPI (backend)

Filosofía y Principios: Local-first, offline-resilient, neuroinclusiva, pull (sin fricción), 100% sin llamadas a APIs de IA en tiempo de ejecución ni costos operativos.

Estado Actual: Etapa 5 completada íntegramente. Todos los servicios, componentes y contratos validados mediante pruebas automatizadas y verificaciones estáticas estrictas.

1. Resumen Ejecutivo de la Etapa 5
La Etapa 5 consolida el sistema de interacción avanzada, accesibilidad auditiva, lógica de evaluación amable, persistencia híbrida local-first y un riguroso esquema de gobernanza y validación técnica. El desarrollo se estructuró en cinco fases modulares consecutivas, garantizando la retrocompatibilidad con las estructuras preexistentes (cruciword:progress) y el aislamiento absoluto de recursos externos mediante un entorno estático y determinista.

2. Detalle de Tareas Ejecutadas y Arquitectura de Módulos
TAREA 1: Sistema de Pistas Estáticas y Lector Local (localSpeechService.js / ClueSpeechBubble.jsx)

Estructura de Datos: Las definiciones y ejemplos contextuales de vocabulario se proveen de forma estática en el JSON del crucigrama (clue_primary y clue_context), eliminando dependencias de IA en tiempo de ejecución.

Lector Local (SpeechSynthesis): Encapsulamiento de la Web Speech API nativa. Se implementó una política de activación exclusiva "Pull" (el audio nunca se dispara de forma automática al enfocar celdas o abrir pistas, requiriendo un clic explícito del usuario). Incluye selección automática de voces en inglés (en-US / en-GB) a velocidad reducida estándar (0.85x) y un modo de lectura lenta (0.65x) para accesibilidad neuroinclusiva. Dispone de degradación elegante (graceful degradation) si el navegador carece de soporte.

TAREA 2: Efectos de Audio Sutiles y Opcionales (ambientAudioService.js / sound_toggle.html)

Sintetizador Web Audio API: Generación procedural local mediante AudioContext utilizando ondas sinusoidales/triangulares con envolvente ADSR suave. Se eliminaron archivos de audio pesados externos (.mp3/.wav).

Señalética Sonora no Punitiva: Tonos ascendentes armónicos para aciertos y clics sutiles para pistas. Errores tipográficos indicados estrictamente de forma visual, sin penalizaciones auditivas agresivas.

Control de Silencio Global: Estado isMuted persistido en localStorage bajo la clave cruciword_audio_muted, gestionado desde un interruptor accesible en la interfaz superior.

TAREA 3: Módulo de Evaluación de Logro Personal y Feedback Post-Partida (achievementCalculator.js / postGameSummaryModal.js)

Cálculo de Puntuación Amable: Puntuación base del 100% por palabra completada. Penalizaciones mínimas opcionales por uso de pistas (-5 pts por pista primaria, -5 pts por contexto) con un piso mínimo positivo inquebrantable de 70 puntos por palabra, evitando frustración y priorizando el aprendizaje a ritmo propio.

Feedback Cualitativo: Panel modal accesible (dialog) que despliega mensajes de aliento personalizados, listados interactivos de palabras aprendidas con soporte de repaso auditivo inmediato y un botón de cierre con enfoque controlado.

TAREA 4: Persistencia Híbrida y Sincronización (progressSyncService.js / storage.js)

Estrategia Local-First: Almacenamiento inmediato en localStorage bajo la estructura unificada cruciword_progress_v1. Cada registro almacena identificador (puzzleId), marca de tiempo (updatedAt), puntaje, palabras aprendidas, métricas de pistas y el booleano de estado synced: false.

Resiliencia e Idempotencia: Sincronización asíncrona hacia el endpoint de backend (POST /api/puzzles/<id>/progress). Al recibir confirmación 200 OK, el registro conmuta a synced: true. Ante fallos de red, el progreso permanece intacto localmente y se reintenta en cargas posteriores o al recuperar conectividad, con desduplicación estricta por puzzleId para evitar duplicados en cola.

TAREA 5: Validación de Calidad, Pruebas y Gobernanza (test_audio_policy_contract.py, test_progress_concurrency.py, HISTORIAL_TECNICO.md)

Contrato Estricto de Audio: Implementación de espías absolutos (spies) sobre window.speechSynthesis, constructores de síntesis, AudioContext, osciladores y nodos de ganancia para garantizar la ausencia total de emisiones o llamadas fantasma en la carga inicial o sin interacción explícita. Bloqueo categórico de fetch, XMLHttpRequest, WebSockets y recursos externos.

Concurrencia Determinista: Simulación mediante promesas compartidas (Promise.all) sobre almacenamiento local concurrente para validar reintentos, almacenamiento corrupto y cardinalidad estricta de la cola de sincronización.

Gobernanza y Verificación Final: Documentación append-only formal en docs/HISTORIAL_TECNICO.md y ejecución inquebrantable de la cadena de validación estática y de pruebas sin tolerar advertencias ni errores.

3. Estado Final de Verificación Técnica
La ejecución final de los comandos de validación estática y pruebas automatizadas sobre la totalidad del código fuente modificado y nuevo arrojó los siguientes resultados oficiales:

Pruebas Automatizadas (Pytest / Node): 222 tests superados de forma exitosa (222 passed).

Verificación Estática y Compilación:

ruff check .: OK (sin advertencias de estilo ni sintaxis).

compileall: OK (compilación limpia de módulos Python).

node --check: OK (verificación estricta en los 17 archivos JavaScript modificados/nuevos, incluyendo static/sw.js y tailwind.config.js).

---

## 🏫 Etapa 6: Aulas Virtuales, RBAC y Analítica Grupal (Diciembre 2026)

### 1. Resumen Ejecutivo y Objetivos
Durante esta etapa, la aplicación evolucionó desde un modelo de práctica puramente individual hacia un ecosistema educativo colaborativo y estructurado entre docentes y estudiantes. Se implementó un esquema integral de Control de Acceso Basado en Roles (RBAC), gestión de aulas virtuales con códigos de invitación únicos y reintentos ante colisiones, asociación personalizada de listas de vocabulario (`HU-09`) y un panel analítico de progreso grupal no punitivo. El proceso se rigió bajo estrictos estándares de calidad, culminando con una suite validada de **270 pruebas automatizadas** superadas con éxito.

### 2. Hitos Técnicos y Arquitectura por Tareas
- **Tarea 1: Roles y Permisos Docentes (RBAC):**
  - Extensión de la estructura de usuarios para diferenciar perfiles de tipo `student`, `teacher` y `admin`.
  - Aislamiento de rutas mediante dependencias de autorización en FastAPI (`get_current_active_user`, `get_current_teacher_user`), garantizando códigos de error controlados (`403` / `404`) ante accesos no autorizados.

- **Tarea 2: Gestión de Aulas Virtuales:**
  - Creación de entidades relacionales (`Classroom`) con identificadores únicos, nombres, descripciones y códigos de invitación autogenerados (`invite_code`), con soporte de estados y fechas de actualización.
  - Matriculación idempotente mediante la tabla asociativa `student_classrooms` con clave primaria compuesta.
  - Soporte para listados duales (`/api/classrooms` y el alias `/enrolled`), operaciones PATCH con rotación de códigos y paneles dinámicos accesibles bajo WCAG AAA.

- **Tarea 3: Asignación de Listas Personalizadas (`HU-09`):**
  - Creación de la tabla intermedia `classroom_word_lists` como fuente de verdad, manteniendo compatibilidad legada con backfill y migración en Alembic (`0f96dbe43d20`).
  - Endpoints dedicados (`POST`, `GET`, `DELETE`) para vinculación y desvinculación de listas de vocabulario por parte de los docentes propietarios.
  - Reutilización eficiente del motor de crucigramas mediante parámetros de consulta (`GET /api/puzzles?classroom_id=...`).

- **Tarea 4: Panel de Seguimiento y Progreso Grupal:**
  - Endpoint protegido `GET /api/classrooms/{classroom_id}/progress` basado en la estructura preexistente `UserProgress` sin requerir nuevas migraciones de base de datos.
  - Generación de resúmenes de avance grupal (porcentaje global, participación y puntuación media) sin exponer métricas invasivas ni tablas de clasificación punitivas.
  - Caché aislada en cliente (`cruciword:classroom-progress`) y actualización del Service Worker a la versión `v12`.

### 3. Validación y Pruebas de Calidad
- **Suite de Pruebas Automatizadas:** 270 tests aprobados sin fallos en `pytest`.
- **Análisis Estático y Compilación:** Linter `ruff` sin advertencias, compilación limpia en Python (`compileall`) y validación sintáctica frontend (`node --check`), asegurando la integridad total de los esquemas mediante Alembic.

---

## Etapa 7: Experiencia Social y Compartir Post-Partida (Diciembre 2026)

### 1. Resumen General y Objetivos
Implementación del componente de fin de partida (modal de éxito al completar el crucigrama) bajo la filosofía "Pull" y de cero fricción del proyecto. Se incorporaron dos acciones de compartición social diferenciadas con textos rigurosamente definidos, manteniendo la horizontalidad, evitando tonos escolares o punitivos y garantizando accesibilidad total (WCAG AAA) sin llamadas a APIs externas en tiempo de ejecución ni costos operativos.

### 2. Decisiones Arquitectónicas y Técnicas

* **Medición Pasiva de Tiempo (`static/js/board.js`):**
  - Se implementó un registro pasivo de la marca temporal (`startedAt = Date.now()`) al renderizar el tablero en memoria local.
  - Se descartó el uso de cronómetros visuales activos (`setInterval`/`setTimeout`) para cumplir estrictamente con la política anti-estrés del proyecto. La duración total (`elapsedSeconds`) se calcula únicamente al completar satisfactoriamente el nivel, inyectándose en el resumen sin alterar los esquemas de backend ni persistir tiempos en base de datos.

* **Modal de Éxito y Componentes UI (`templates/partials/post_game_summary.html` & `static/js/postGameSummary.js`):**
  - Incorporación de dos botones de acción principales con diseño de alto contraste, un área táctil mínima de 48x48 px y acento visual diferenciado:
    1. `🚪 Invitar a jugar un rato`
    2. `☕ Contá cómo te fue`
  - **Mecanismo de Copiado al Portapapeles:** Al pulsar cualquier botón, se detiene automáticamente cualquier voz o síntesis de audio activa, se compila el mensaje correspondiente utilizando el origen actual (`location.origin`) y se ejecuta `navigator.clipboard.writeText(...)`.
  - **Respaldo Robusto (Fallback):** Si la API del portapapeles no está disponible o falla, se despliega y selecciona automáticamente un `textarea` dedicado (`data-share-fallback`), confirmando la acción de manera accesible mediante una región `aria-live` (`data-summary-status`). Se prescindió deliberadamente de `navigator.share` y peticiones de red externas.

* **Textos Predefinidos Oficiales:**
  - **Mensaje 1 (Invitación Directa):**
    ```text
    ¿Podés salir a jugar un rato? 🚪
    Entrá a despejarte (y despabilar las neuronas 🧠⚡), es gratis:

    🧩 Nivel [Nivel]
    ⏱️ Tiempo: [Minutos:Segundos] | 💡 Pistas: [Cantidad]

    [URL de la app]
    ```
  - **Mensaje 2 (Relato y Experiencia):**
    ```text
    ¡Salí a jugar y lo pasé re lindo!
    Resolví el CruciWord. Me entretiene, voy fijando palabras en inglés y de paso muevo un poco las neuronas. 🧠⚡

    🧩 Nivel [Nombre o Número]
    ⏱️ Tiempo: [Minutos:Segundos] | 💡 Pistas usadas: [Cantidad]

    Si quieren despejarse un rato y mover la cabeza, pasen por acá, es gratis: [URL de la app]
    ```

* **Control de Teclado (`static/js/keyboard.js`):**
  - Se añadió una guardia de eventos `keydown` global para ignorar la interacción con el tablero mientras el modal de resumen se encuentre abierto (`[data-summary-dialog][open]`), evitando modificaciones involuntarias en las celdas durante la visualización del éxito.

* **Actualización del Service Worker y PWA (`static/sw.js` & `app/main.py`):**
  - Incremento de la versión de caché a `cruciword-static-v13`.
  - Configuración explícita del encabezado `Service-Worker-Allowed: /` en el servidor FastAPI y registro del Service Worker con scope raíz (`/`) para garantizar el funcionamiento offline-first del flujo actualizado.

### 3. Validación y Pruebas de Calidad
- **Suite de Pruebas Automatizadas:** Extensión y validación exitosa de los tests unitarios e integración en `tests/test_post_game_summary.py`, `tests/test_instant_check.py`, `tests/test_frontend.py` y `tests/test_audio_policy_contract.py`.
- **Resultados de Ejecución:**
  - `pytest -q -W error`: 276 pruebas pasadas satisfactoriamente (0 fallos).
  - `ruff check .`: Validación de estilo de código limpia y sin advertencias.
  - `compileall` y `node --check`: Verificación estática de sintaxis Python y JavaScript completada con éxito.

---


## Etapa: Integración de Packs Dinámicos y Rediseño de Acción Principal (v21 – v22)
**Fecha:** 2 de diciembre de 2026

### 1. Resumen Ejecutivo
Se evolucionó la arquitectura de **CruciWord** para incorporar un sistema modular de **Packs de práctica** a demanda, permitiendo cargar bloques temáticos y minicrucigramas sin depender únicamente del esquema tradicional de niveles en base de datos. Adicionalmente, se optimizó la experiencia de usuario (UX) centralizando la acción de comprobación de respuestas en la interfaz principal.

---

### 2. Arquitectura e Implementación Técnica

#### Backend y Seguridad (`v21`)
* **Servicio de Packs (`app/services/pack_service.py`):** Implementación del descubrimiento determinista de manifiestos (`pack.json`) bajo `app/data/packs`, validación estricta de identificadores (`pack_id`, `block_id`, `mini_id`) contra *path traversal* y sanitización de cargas útiles (*payloads*) para eliminar los campos `answer` y `solutions` antes de enviarlos al cliente.
* **Esquemas y API (`app/schemas/pack.py`, `app/api/routes/packs.py`):**
  * `GET /api/packs`: Listado de manifiestos disponibles con resúmenes de bloques.
  * `GET /api/packs/{pack_id}/blocks/{block_id}`: Detalle del bloque y minicrucigramas jugables sanitizados.
  * `POST /api/packs/{pack_id}/blocks/{block_id}/minis/{mini_id}/check`: Validación de respuestas estrictamente del lado del servidor utilizando los archivos JSON crudos internos.
* **Contenido Pedagógico:** Integración del primer paquete **A1 Starter Pack 1** compuesto por 4 bloques temáticos (*Daily life*, *Food and drinks*, *Animals and nature*, *People and school*) con 6 minicrucigramas cada uno (24 crucigramas en total).

#### Frontend y Experiencia de Usuario (`v21` – `v22`)
* **Selector Dual (`static/js/packSelector.js`, `templates/partials/game_demo.html`):** Incorporación de un conmutador de fuente (`Crucigrama del curso` vs. `Packs de práctica`) que alterna dinámicamente entre los controles de base de datos y los selectores de Pack, Bloque y Minicrucigrama.
* **Modo Pack y Persistencia Local (`static/js/board.js`, `static/js/api.js`):** Normalización de minicrucigramas al motor de grilla existente (`grid-engine.js`), restauración automática de foco en la primera celda activa y registro de mejores marcas exclusivamente en `localStorage` para partidas de práctica.
* **Prominencia de la Acción de Comprobación (`templates/partials/virtual_keyboard.html`, `static/css/themes.css`):** Se retiró el botón de verificación de la esquina del teclado virtual y se creó una barra de acciones principal y central (`.cw-check-bar` / `.cw-button--check`) ubicada entre las pistas y la grilla, mejorando la visibilidad y la retroalimentación inmediata.
* **Caché Offline:** Actualización del Service Worker (`static/sw.js`) hasta la versión **`cruciword-static-v22`**, precargando los nuevos módulos y estilos.

---

### 3. Verificación y Control de Calidad
* **Cobertura de Pruebas:** Creación de `tests/test_packs_api.py` y actualización de `tests/test_frontend.py`, `tests/test_grid_navigation.py` y `tests/test_stage4_matrix.py` para validar ausencia de filtración de soluciones, manejo de errores 404, orden del DOM y versión de caché.
* **Resultados de Ejecución:** Suite completa aprobada (**316 tests pasados** en `pytest` y análisis estático limpio con `ruff`).
* **Control de Versiones:** Cambios consolidados y publicados en la rama `main` del repositorio remoto en GitHub (`9b6d872..dd8175d`).

---

## Etapa: Iteración y Corrección de Errores de UI/UX (v23)
**Fecha:** 4 de diciembre de 2026  
**Versión del Service Worker:** `v23`  
**Estado de Validación:** 318 pruebas unitarias y de integración superadas exitosamente (`pytest`)

### 1. Resumen Ejecutivo
En esta fase de desarrollo se abordó la resolución integral de cinco incidencias críticas reportadas en la interfaz de usuario (UI) y la experiencia de usuario (UX), enfocándose en la estabilidad visual, la accesibilidad de las herramientas de juego, la navegación fluida y la correcta gestión de la versión de la Aplicación Web Progresiva (PWA). Todas las soluciones se implementaron respetando estrictamente la arquitectura *offline-first*, la validación estricta de grillas en el servidor (FastAPI), el mantenimiento de cero costos de ejecución y la ausencia de llamadas a APIs externas de Inteligencia Artificial en tiempo de ejecución.

---

### 2. Detalle Técnico de los Cambios Implementados

#### A. Corrección de Solapamiento en el Encabezado (Header)
* **Incidencia:** Los controles superiores de estilos/temas (*Papel crema*, *Edición domingo*, *Pizarra nocturna*, *Sonido silenciado*) colisionaban visualmente y se solapaban con el logotipo y el contenedor principal del encabezado.
* **Solución Técnica:** Se reestructuró el diseño utilizando un modelo flexible (*flexbox*) optimizado en el archivo de estilos y partials (`header.html` y `themes.css`). Se implementó la clase contenedora `.cw-header__inner` para garantizar una distribución responsiva y limpia del espacio en pantallas de diferentes anchos.

#### B. Corrección de Desbordamiento del Título "CRUCIWORD"
* **Incidencia:** La palabra clave `"CRUCIWORD"` en la tarjeta de bienvenida principal excedía los límites del contenedor, provocando cortes tipográficos y desbordamiento horizontal.
* **Solución Técnica:** Se ajustó la regla tipográfica implementando `font-size: clamp(1.75rem, 10vw, 4.5rem);`. Además, para contrarrestar la cascada global de envoltura (`overflow-wrap: anywhere` aplicada en `.cw-card` y `.cw-lead`), se añadió un bloque de anulación específica (`.cw-card .cw-title`) con `overflow-wrap: normal` y `word-break: keep-all`, logrando que el título se adapte de manera fluida sin deformarse.

#### C. Implementación del Enlace y Comportamiento del Botón "VER TEMAS"
* **Incidencia:** El botón inferior / enlace anclado a `#temas` no realizaba ninguna acción de desplazamiento ni activaba de forma interactiva el selector de temas de la aplicación.
* **Solución Técnica:**
  * Se asignó el identificador `id="temas"` en el componente correspondiente (`theme_switcher.html` / `index.html`).
  * Se programó en el script de gestión (`theme.js`) un interceptor para los hipervínculos con destino `#temas`, habilitando un desplazamiento suave (*smooth scroll*), enfoque de accesibilidad (`focus()`) y un efecto visual de resaltado temporal sobre el selector de temas.

#### D. Reincorporación y Gestión del Botón de Pistas / Sinónimos
* **Incidencia:** La funcionalidad interactiva para solicitar pistas o sinónimos adicionales durante el desarrollo de la partida se encontraba ausente en la interfaz de juego.
* **Solución Técnica:**
  * Se restauró el componente interactivo en la cabecera de juego (`game_demo.html` y `clue_speech_bubble.html`).
  * Se conectó la lógica del botón de pistas directamente con la propiedad existente `static_hint` provista por el backend, evitando modificar rutas o crear nuevos endpoints innecesarios.
  * Se implementó en `board.js` el control de estado de pistas (`resetHint()`, `showHint()` y `registerHintUse()`) junto con un mecanismo de respaldo (*fallback*) offline basado en atributos de datos (`data-clue-hint-text`), asegurando el conteo y la restricción por palabra sin duplicar eventos de emisión.

#### E. Recuperación del Botón de Audio / Text-to-Speech
* **Incidencia:** Se había perdido el acceso directo para reproducir la síntesis de voz de las definiciones, pistas o palabras en curso.
* **Solución Técnica:**
  * Se reincorporó el botón de audio conectándolo a la API nativa del navegador (`window.speechSynthesis`).
  * Se reubicó el control de audio (`data-clue-audio`) de manera limpia dentro de la cabecera de la demostración (`.cw-demo-head`), eliminando bloques obsoletos y asegurando el cumplimiento estricto de los contratos de prueba unitaria de unicidad de elementos.

#### F. Actualización del Service Worker y Versión de Caché
* **Incidencia:** Era necesario invalidar las cachés previas del navegador para reflejar de manera inmediata los cambios de estilos y scripts en los dispositivos de los usuarios.
* **Solución Técnica:** Se incrementó la versión del Service Worker de `cruciword-static-v22` a `cruciword-static-v23` (`sw.js`) y se actualizaron de forma sincronizada las aserciones correspondientes en la suite de pruebas del frontend (`tests/test_frontend.py`).

---

### 3. Validación y Control de Calidad
* **Pruebas Automatizadas:** Se ejecutó la suite completa de pruebas con `pytest`, obteniendo un resultado de **318 pruebas pasadas exitosamente** (`318 passed`) sin errores ni advertencias de regresión.
* **Verificación de Estilo y Sintaxis:** Se realizaron las validaciones de sintaxis y linter correspondientes (`node --check`), confirmando la integridad del código JavaScript modificado.

---

## Etapa 8: Experiencia Contextual Visual y Accesibilidad Móvil (v24.1)
**Fecha:** 5 de diciembre de 2026  
**Módulo:** Experiencia Contextual Visual y Accesibilidad Móvil  
**Versión de Caché:** `cruciword-static-v25`

### 1. Resumen Ejecutivo
La Etapa 8 (`v24.1`) se centró en enriquecer la experiencia de comprensión lectora y apoyo visual de la aplicación mediante la introducción del sistema de **"Palabras en Contexto"**. Esta funcionalidad sustituyó componentes obsoletos en la interfaz principal por un panel desplegable optimizado para dispositivos móviles (*mobile-first*), garantizando la persistencia del modelo de arquitectura *offline-first* y preservando de forma estricta la restricción de cero costo de ejecución y ausencia de llamadas a APIs externas de Inteligencia Artificial en tiempo de ejecución.

---

### 2. Alcance y Modificaciones Arquitectónicas

#### 2.1. Interfaz de Usuario y Estructura HTML (`templates/index.html`)
* **Retirada de elementos obsoletos:** Se eliminó por completo el botón e hipervínculo de navegación `VER TEMAS` (`<a class="cw-button" href="#temas">`), centralizando dicha función en el encabezado superior.
* **Incorporación de controles de contexto:** Se añadió un botón interactivo secundario (`PALABRAS EN CONTEXTO`) provisto de los atributos de accesibilidad reglamentarios (`type="button"`, `data-context-toggle`, `aria-expanded="false"`, `aria-controls="cw-context-panel"`).
* **Contenedor desplegable:** Se estructuró un panel de ancho completo (`id="cw-context-panel"`, `data-context-panel`, estado inicial oculto mediante `hidden`), que integra un título descriptivo, un contenedor de estado dinámico (`<p data-context-status role="status" aria-live="polite">`) y una lista vertical optimizada (`<ul data-context-list>`).

#### 2.2. Lógica Frontend y Módulo de Contexto (`static/js/wordContext.js`)
* Se desarrolló un nuevo módulo estructurado como función autoejecutable IIFE (`window.CruciWordContext`) operando estrictamente en el cliente sin dependencias de red externas (`fetch`, protocolos HTTP externos o APIs de IA).
* **Diccionarios locales y resolución de datos:**
  * Se implementó un mapeo estático (`CONTEXT_BY_CLUE`) para cubrir las pistas semilla (*seed*) del sistema.
  * Se configuró un motor de expresiones regulares (`EMOJI_BY_KEYWORD`) para asociar dinámicamente oraciones y emojis representativos a los paquetes de práctica (*packs*).
* **Directrices tipográficas y de renderizado:** Se prohibió el uso de marcas tipográficas pesadas (tales como etiquetas `<strong>`, `<b>` o inyección mediante `innerHTML` en las oraciones) empleando exclusivamente nodos de texto seguro (`document.createTextNode` / `textContent`) para garantizar una legibilidad fluida y limpia en pantallas verticales.
* Se expuso el método `render(detail)` para enlazarse de forma reactiva con el cambio de minicrucigrama y `renderInitial()` para procesar el marcado estático inicial garantizando la resiliencia *offline*.

#### 2.3. Sincronización del Tablero (`static/js/board.js`)
* Se amplió el método `loadPackMini` para asegurar la propagación correcta del arreglo de entradas (`entries: mini.entries || []`) dentro del objeto de detalle del estado.
* Se añadió el enlace de control para disparar la actualización contextual (`if (window.CruciWordContext) window.CruciWordContext.render(detail);`) cada vez que se renderiza el tablero.

#### 2.4. Enlaces de Recursos y Estilos Visuales
* **Plantilla Base (`templates/base.html`):** Se integró la carga del script diferido (`defer`) para `/static/js/wordContext.js` de manera previa a la inicialización de `board.js`.
* **Hoja de Estilos (`static/css/themes.css`):** Se incorporaron reglas *mobile-first* para los componentes `.cw-context`, la lista vertical `.cw-context__list`, el formateo tipográfico de las oraciones sin negritas con `overflow-wrap: anywhere`, los emojis asociados y los selectores de visibilidad del atributo `[hidden]`, asegurando un área táctil mínima de `48px` para los botones secundarios.

---

### 3. Gestión de Caché y Service Worker (`static/sw.js`)
* Se incrementó el identificador de caché estático a la versión `cruciword-static-v25` para invalidar de forma limpia las versiones precedentes (`v23`/`v24`).
* Se añadió el recurso `/static/js/wordContext.js` al arreglo de precarga (`PRECACHE_URLS`), garantizando la disponibilidad inmediata en escenarios sin conexión mediante la estrategia de caché local.

---

### 4. Aseguramiento de Calidad y Pruebas Automatizadas
* **Suite de Frontend (`tests/test_frontend.py`):**
  * Se actualizaron las referencias de versión del Service Worker a `v25` e incorporaron aserciones estrictas para validar la ausencia del texto/botón `VER TEMAS`, la presencia del botón `PALABRAS EN CONTEXTO`, la existencia de los atributos de accesibilidad (`aria-controls`, `aria-expanded`, `data-context-*`) y el estado inicial oculto del panel.
  * Se añadió el nuevo módulo al conjunto de comprobaciones de *assets* estáticos y de restricciones contra fuentes externas en tiempo de ejecución.
  * Se implementó una prueba unitaria específica para validar la existencia del objeto global `CruciWordContext`, su diccionario y la construcción limpia de las oraciones basadas en nodos de texto.
* **Validación de Integridad en Módulos Conexos:** Se actualizaron las referencias de versión en las pruebas de navegación de grillas (`tests/test_grid_navigation.py`) y de matrices de estado (`tests/test_stage4_matrix.py`).
* **Verificación de Sintaxis y Ejecución:** Se validó la correcta ejecución estática de los scripts mediante `node --check` y se certificó el 100% de éxito en la suite integral de pruebas automatizadas mediante `pytest`.

---


Informe Técnico: Arquitectura Multipantalla Mobile-First y Resiliencia TTS Offline (CruciWord v25.0)

Fecha: 06 de Diciembre de 2026

Versión de Service Worker: cruciword-static-v27

Estado de Pruebas: 332 passed (Pytest), ruff check . (Sin errores), node --check (Validado)

1. Resumen Ejecutivo

En esta iteración se resolvieron dos desafíos críticos para la experiencia en dispositivos móviles de CruciWord bajo su arquitectura offline-first y de costo operativo cero:

Rediseño de Navegación (Etapa 9 - v25.0): Se eliminó el desplazamiento vertical extenso (scroll infinito) en pantallas móviles mediante la transición hacia una arquitectura de 3 vistas exclusivas (Portada, Tablero y Resumen), adoptando una estética minimalista inspirada en revistas de crucigramas impresas y cómic clásico entintado.

Hardening de Síntesis de Voz Offline (TTS): Se resolvió el fallo silencioso en la reproducción de audio en navegadores móviles y de escritorio mediante el manejo asíncrono del evento voiceschanged, implementación de cascada de respaldo (fallback) de voces y la incorporación de un sistema preventivo de diagnóstico y ayuda para el usuario final.

2. Arquitectura Multipantalla e Identidad Visual

2.1. Separación de Vistas Exclusivas (static/js/views.js y templates/)

Se desacopló la interfaz monolítica en tres paneles independientes controlados mediante el módulo Vanilla ES5 CruciViews (window.CruciViews), sin dependencias externas ni enrutadores pesados:

Vista Portada (templates/partials/view_portada.html): Contiene la presentación, los selectores de Pack/Bloque/Nivel, el desplegable de Palabras en Contexto y un elemento <details> colapsable para las funciones secundarias de Cuenta y Aulas (reduciendo el ruido visual).

Vista Tablero (templates/partials/game_demo.html): Optimizada para el viewport móvil. Incluye una barra de herramientas compacta con acceso directo para volver a la portada, solicitar pista y reproducir audio, junto con un carrusel horizontal con scroll-snap para las pistas en pantallas pequeñas.

Vista Resumen (templates/partials/post_game_summary.html): Reemplaza el comportamiento modal anterior por una vista integrada de cierre de partida con acceso directo al siguiente minicrucigrama ([data-next-mini]), conservando compatibilidad de respaldo con <dialog> para los entornos de prueba automatizados.

2.2. Estética de Revista Impresa y Cómic Entintado

Iconografía SVG Inline (templates/partials/icons.html): Se incorporaron macros Jinja ultraligeras con trazo de tinta artesanal (stroke="currentColor"), destacando el indicador de esquina doblada (dog-ear) en la zona ergonómica inferior derecha para simular el paso de página.

Hojas de Estilo (static/css/themes.css): Se definieron contenedores estilo viñeta con bordes sólidos de tinta (2px–3px), sombras duras desplazadas sin desenfoque (blur: 0) y compatibilidad total con los temas visuales existentes (Papel Crema, Edición Domingo y Pizarra Nocturna).

3. Resiliencia del Motor de Audio Offline (TTS)

3.1. Carga Asíncrona y Cascada de Respaldo (static/js/localSpeechService.js)

Los motores de síntesis de voz nativos del navegador (window.speechSynthesis) suelen devolver un arreglo vacío en la carga inicial en sistemas móviles (especialmente Android/Chrome). Para evitar fallos silenciosos:

Gestión de voiceschanged: Se implementó un mecanismo de espera segura con token de generación y un temporizador de respaldo de ~400 ms si el evento del sistema operativo no se dispara a tiempo.

Selección Jerárquica de Voz (getVoice()): Se estableció una ruta de degradación elegante:

Coincidencia exacta con en-US o en-GB.

Cualquier variante disponible con prefijo en-*.

Primera voz disponible en el sistema operativo (voices[0]).

Limpieza de Cola: Ejecución preventiva de synth.cancel() antes de nuevas locuciones y cancelación limpia de pendientes al invocar stop().

3.2. Diagnóstico Contextual y Guía de Usuario (static/js/audio.js y audio_help.html)

Aviso Inteligente en Tablero: Si la síntesis de voz falla por ausencia de paquetes TTS en el dispositivo, se muestra una notificación accesible (role="status", aria-live="polite") debajo de la barra de herramientas sin interrumpir el flujo de juego, ignorando errores derivados de interrupciones manuales del usuario.

Guía de Solución en Portada (templates/partials/audio_help.html): Al detectarse un fallo real de audio, la aplicación despliega automáticamente la tarjeta de ayuda en la Portada con instrucciones sencillas para descargar los paquetes de voz en inglés en dispositivos Android y computadoras.

4. Caché Offline y Aseguramiento de Calidad (QA)

Service Worker (static/sw.js): Actualizado a la versión cruciword-static-v27, precargando el nuevo módulo views.js y los activos actualizados para garantizar operatividad total sin conexión a internet.

Cobertura de Pruebas:

tests/test_local_speech_service.py: Validación de espera asíncrona, fallback de idiomas y limpieza de temporizadores.

tests/test_clue_speech_integration.py: Simulación de fallos de inicio, reintentos y prevención de falsos positivos al detener manualmente.

tests/test_frontend.py: Verificación de las 3 vistas exclusivas, atributos data-*, iconografía SVG inline, estilos de viñeta y precaché v27.

---

# Etapa 10: QA Mobile Fixes, Flujo de Usuario y Persistencia por Cuenta

- **Fecha:** 2026-12-07
- **Proyecto:** CruciWord (PWA educativa de crucigramas en inglés — niveles CEFR)
- **Arquitectura y restricciones:** FastAPI, Vanilla JS (ES5/ES6 sin frameworks), CSS con variables de tema (*Papel Crema*, *Edición Domingo* y *Pizarra Nocturna*), diseño *offline-first* y cero costo (sin llamadas a APIs externas de IA ni servicios pagos en tiempo de ejecución; `/api/` excluido de caché del Service Worker; 3 vistas exclusivas en `CruciViews`: `portada`, `tablero` y `resumen`; preservación de hooks `data-*` y exactamente 2 ocurrencias de `inputmode="none"`).

## Resumen ejecutivo

En esta etapa se consolidó el flujo de cuenta y persistencia de práctica tanto en local (`localStorage` con aislamiento por alcance `guest` vs. `user:<id>` y cola sincronizada) como en backend (`user_practice_states` y endpoints `GET/PUT /api/users/me/practice`). Asimismo, se reordenó la vista **Portada** para priorizar la cuenta y la selección de partida antes de jugar, se reubicaron **Palabras en Contexto** y la ayuda de voz sin conexión dentro de **Tablero**, se mejoró la usabilidad en móvil (desplazamiento horizontal de pista activa, alto contraste en los 3 temas, iconos SVG de sonido y pistas sin repetir definición) y se actualizó el Service Worker a `cruciword-static-v28`.

## Cambios implementados

### 1. Persistencia local por cuenta, autoguardado y sincronización
- **`static/js/storage.js`:** incorporación de gestión de alcance (`guest` por defecto y `user:<id>`), migración única de progreso `guest` hacia un scope de usuario vacío sin sobrescribir perfiles existentes, preservación de datos locales al cerrar sesión y etiquetado/filtrado por `owner_id` en la cola de sincronización para evitar mezclar envíos entre cuentas.
- **`static/js/practiceState.js` (nuevo módulo):** centralización de selección activa, claves de ítem (`puzzle:<id>` y `pack:<packId>:<blockId>:<miniId>`), *snapshots* de progreso (letras, respuestas, pistas usadas, puntaje, palabras resueltas, estado completado y detalle cacheado), fusión por `updated_at` y emisión de `cruciword:practicerestored`.
- **`static/js/board.js`, `static/js/packSelector.js`, `static/js/api.js` y `static/js/app.js`:** integración de `CruciPractice` con autoguardado con *debounce* (cambios de grilla, pistas, comprobación, resumen, `pagehide` y `visibilitychange`), respaldo *offline* de la última grilla, caché de perfil y restauración resiliente de sesión, y drenado coalescente de colas al reconectar.

### 2. Backend de estado de práctica (`user_practice_states`)
- **Modelo y migración (`models.py` y migración `8f3d2a1c7b90`):** nueva tabla `user_practice_states` con unicidad `(user_id, item_key)` y relación en cascada desde `users.id` (y referencia opcional a `puzzles.id`), preservando `UserProgress` y las métricas de aulas sin cambios disruptivos.
- **Esquemas y rutas (`app/schemas/practice.py`, `app/api/routes/practice.py` y `app/main.py`):** endpoints autenticados `GET /api/users/me/practice` y `PUT /api/users/me/practice` con validación estricta de `source` (`puzzle` | `packs`), longitudes de identificadores, coordenadas `row:col`, letras `A-Z`, tamaño máximo de *snapshot*, verificación de existencia de *puzzle* o *pack/bloque/mini* y ausencia de filtración de soluciones.

### 3. Reordenamiento de vistas y reubicación de ayudas
- **`templates/partials/view_portada.html`:** orden vertical estructurado con **"Mi cuenta y mis aulas"** (`<details class="cw-card cw-extra" data-extra="cuenta" open>`) al inicio, seguido del selector de Nivel/Pack/Bloque y un único botón **"JUGAR AHORA"** (`data-view-go="tablero"`) al pie. Se retiraron de Portada los accesos/paneles de **Palabras en Contexto** y `audio_help.html`, y se ajustó `#pista-ejemplo` para mostrar definición y una oración de ejemplo distinta sin etiquetarla como sinónimo.
- **`templates/partials/game_demo.html` y `static/js/audio.js`:** reubicación de **Palabras en Contexto** (`#cw-context-panel`, colapsado por defecto) debajo del teclado en Tablero, colocación de `audio_help.html` debajo del control de audio/sonido y actualización de referencias textuales hacia el Tablero.

### 4. Mejoras de interfaz, audio, pistas y Service Worker
- **Iconos de sonido (`templates/partials/icons.html`, `templates/partials/sound_toggle.html` y `static/js/ambientAudioControls.js`):** macros SVG inline `.cw-sound-icon--on` y `.cw-sound-icon--muted` con `stroke="currentColor"` y alternancia mutuamente excluyente controlada por `sync()` mediante `hidden`.
- **Pista activa en móvil y temas (`static/js/board.js` y `static/css/themes.css`):** desplazamiento horizontal suave en `[data-clue-list]` alineando `.cw-clue--active` al margen izquierdo (respetando `prefers-reduced-motion` y entornos sin *overflow* o *mocks* Node) y estilo de alto contraste con borde de tinta marcado en *Papel Crema*, *Edición Domingo* y *Pizarra Nocturna*.
- **Pistas sin repetir definición (`static/js/board.js`):** normalización y comparación de `static_hint` frente a `clue_text` en `hintMessage()` y `showHint()`, recurriendo a ejemplo contextual, longitud de palabra o mensaje guía sin exponer ni inferir respuestas.
- **Service Worker (`static/sw.js`):** actualización de `CACHE_NAME` a `cruciword-static-v28` y precaché de `static/js/practiceState.js`.

## Verificación y QA
- **Suite de pruebas (`pytest`):** 345 pruebas en verde, incluyendo cobertura de API de práctica, esquema de base de datos, estructura de vistas/hooks y persistencia/aislamiento por cuenta.
- **Calidad estática y sintaxis:** `ruff check .`, `compileall`, `node --check` sobre los módulos JS/SW y compilación CSS (`npm run build:css`) completados sin errores.


---


Informe Técnico — CruciWord (Cierre de bloque UX y flujo — cruciword-static-v31)Resumen de tareas completadasGuía de audio en PC y etiqueta de selector: se sumó en audio_help.html la indicación de cerrar y volver a abrir el navegador tras instalar una voz en inglés (y reiniciar el equipo si hiciera falta), y se renombró la etiqueta de portada a "Curso / Packs".   Confirmación de registro y resumen de práctica: se incorporó el aviso visible de registro (data-auth-confirm) y el bloque de práctica guardada (data-account-practice) en auth_panel.html, api.js, practiceState.js y themes.css, mostrando nivel CEFR, fuente, título y progreso actualizados en los eventos de sesión y práctica.   Sección "Aulas virtuales" desplegable: se transformó en <details> / <summary> con estilos accesibles en classroom_panel.html y themes.css, e incrementó la caché a cruciword-static-v29.   Botón de avance tras comprobar: se sumó "SIGUIENTE CRUCIGRAMA" (data-next-mini) en game_demo.html, se actualizó packSelector.js para vincular todos los [data-next-mini] mediante querySelectorAll reutilizando advance(), se ajustó el estilo en themes.css y se subió la caché a cruciword-static-v30.   Pistas sin repetir definición: se expuso synonym_hint en esquema, grilla, API y preview de portada sin tocar los JSON de packs ni filtrar respuestas; se actualizaron board.js, clue_speech_bubble.html y game_demo.html con prioridad Sinónimo -> Pista -> Ejemplo sin repetir la definición, y se subió la caché a cruciword-static-v31.   Validación y restricciones preservadasPruebas y linter: python -m pytest -q con 350 passed y python -m ruff check . con All checks passed.   Restricciones del proyecto: cero costo, cero llamadas a IA en tiempo de ejecución, offline-first (cruciword-static-v31), 3 vistas exclusivas preservadas, inputmode="none" mantenido en 2 ocurrencias y sin "Perfil" estático en HTML.   


---


### Actualización — Auditoría y blindaje de referencia `cruciword-static-v31` (09/12/2026)

- **Estado de referencia:** `cruciword-static-v31` (con *commit* local previo sobre el bloque UX y flujo).
- **Auditoría en modo lectura:** se verificó `static/sw.js` (`CACHE_NAME = "cruciword-static-v31"` y `PRECACHE_URLS` completo con `/` + CSS + 20 módulos JS + manifest + 4 íconos + 4 fuentes `woff2` alineado con `templates/base.html`) y la cobertura de invariantes en `tests/test_frontend.py` (3 vistas exclusivas `portada`, `tablero` y `resumen`; hooks `data-*`; 2 ocurrencias exactas de `inputmode="none"`; ausencia de `"Perfil"` y comportamiento *offline*/*Service Worker*).
- **Ajuste aplicado:** se endureció en `tests/test_frontend.py` la prueba de precaché de módulos del *Service Worker* para exigir explícitamente `storage.js`, `theme-init.js`, `theme.js` y `app.js`.
- **Caché y restricciones:** no se modificó `static/sw.js` ni se requirió *bump* de `CACHE_NAME` al tratarse exclusivamente de una prueba de regresión. Se mantuvieron intactas las reglas de cero costo, ausencia de llamadas externas de IA en tiempo de ejecución y diseño no punitivo de baja fricción.
- **Validaciones:** `python -m pytest tests/test_frontend.py -q` (`62 passed`) y `python -m ruff check .` (`All checks passed!`), con árbol de trabajo limpio salvo `tests/test_frontend.py`.

# Informe Técnico — CruciWord (Etapa 12)

- **Proyecto:** CruciWord — PWA educativa *offline-first* de crucigramas de vocabulario en inglés
- **Fecha:** 09/12/2026
- **Referencia de caché previa:** `cruciword-static-v31`
- **Referencia de caché al cierre de Etapa 12:** `cruciword-static-v33`
- **Estado de validación final:** `352 passed` en `pytest`, `ruff check .` en verde y `node --check` `OK (exit 0)`

---

## 1. Alcance y restricciones cumplidas

El desarrollo de la Etapa 12 mantuvo todas las restricciones estructurales y de diseño del proyecto:

- **Cero costo y cero red/IA en *runtime*:** sin servicios pagos, sin llamadas externas a IA y sin red en tiempo de ejecución.
- **Arquitectura *offline-first*:** actualización coordinada del *Service Worker* (`static/sw.js`) y `PRECACHE_URLS` ante cambios en activos estáticos cacheados, con *bump* de versión (`v31` -> `v32` -> `v33`) y actualización de aserciones en la suite de pruebas.
- **Invariantes de interfaz y flujo:**
  - Tres vistas exclusivas (`portada`, `tablero`, `resumen`) preservadas.
  - *Hooks* `data-*` existentes intactos.
  - Exactamente 2 ocurrencias de `inputmode="none"` sin alterar.
  - Ausencia de `"Perfil"`.
  - Enfoque no punitivo de baja fricción, estética de papel/viñeta y formato compacto en móvil.

---

## 2. Resumen de ejecución por bloques

### Bloque 1 — Feedback compacto móvil sin fricción (`v31` -> `v32`)

- **`templates/partials/footer.html`:** control desplegable compacto de 1 línea (`<details data-feedback-control>`) con `<summary data-feedback-toggle>¿Te sirvió?</summary>`, tres opciones neutras (`data-feedback-option="util|masomenos|nomejor"`) y `<p data-feedback-status role="status" aria-live="polite">`, sin texto libre, sin PII ni exposición de datos sensibles.
- **`static/js/storage.js`:** clave `cruciword:feedback` y *helpers* `getFeedback()` / `setFeedback(value)` con validación estricta de valores permitidos o `null` y manejo seguro ante falta de almacenamiento.
- **`static/js/feedback.js`:** nuevo módulo que expone `window.CruciFeedback = { getChoice, setChoice }`, sincroniza `aria-pressed` y estado visual, y muestra confirmación `"Gracias."` sin `fetch`, XHR ni URLs externas.
- **`static/css/themes.css`:** estilos compactos `.cw-feedback-*` (`summary` de 1 línea, altura táctil mínima de `48px` y alto contraste acorde a los temas existentes).
- **`templates/base.html` y `static/sw.js`:** carga de `feedback.js` con `defer` antes de `app.js`, inclusión en `PRECACHE_URLS` y *bump* a `cruciword-static-v32`.

### Bloque 2 — Curaduría de packs, rotación contextual y pistas (`v32` -> `v33`)

- **Pack temático `A1-P01` (4 bloques × 6 minis):** reorientación del enfoque hacia vocabulario cotidiano y tecnológico inicial transparente (`block_01_daily_life_and_tech.json` en reemplazo de `block_01_daily_life.json`), manteniendo carga acotada para móvil y determinismo (`committed == regenerado`).
- **Corpus, esquema, servicio y generador:** ajustes en `app/data/pack_corpus.py`, `app/schemas/pack.py`, `app/services/pack_service.py`, `scripts/build_pack.py` y archivos de `app/data/packs/A1/pack_01/`.
- **Cadena de pistas:** prioridad `Sinónimo -> Pista -> Ejemplo` sin repetir nunca la definición (dejando `synonym_hint` vacío cuando no exista un sinónimo real y apoyándose en `static_hint`).
- **Rotación contextual:** rotación determinista al siguiente bloque/tema al completar el último mini del bloque actual, persistida localmente en `static/js/packSelector.js` y `static/js/storage.js`, con *bump* a `cruciword-static-v33` en `static/sw.js`.

### Revisión final de cierre de Etapa 12

- Auditoría integral del árbol de trabajo, invariantes, persistencia local, rotación, pistas y caché `cruciword-static-v33` sin hallazgos bloqueantes ni archivos residuales.

---

## 3. Verificaciones ejecutadas al cierre

- `python -m pytest -q`: `352 passed in 186.67s` (`0:03:06`)
- `python -m ruff check .`: `All checks passed!`
- `node --check` sobre `static/js/api.js`, `static/js/feedback.js`, `static/js/storage.js`, `static/js/packSelector.js` y `static/sw.js`: `OK (exit 0)`

### Estado del árbol de trabajo (`git status -s`)

- **Modificados (`M`):**
  - `app/data/pack_corpus.py`
  - `app/data/packs/A1/pack_01/block_02_food_and_drinks.json`
  - `app/data/packs/A1/pack_01/block_03_animals_and_nature.json`
  - `app/data/packs/A1/pack_01/block_04_people_and_school.json`
  - `app/data/packs/A1/pack_01/pack.json`
  - `app/schemas/pack.py`
  - `app/services/pack_service.py`
  - `scripts/build_pack.py`
  - `static/css/themes.css`
  - `static/js/api.js`
  - `static/js/packSelector.js`
  - `static/js/storage.js`
  - `static/sw.js`
  - `templates/base.html`
  - `templates/partials/footer.html`
  - `tests/test_frontend.py`
  - `tests/test_grid_navigation.py`
  - `tests/test_packs_api.py`
  - `tests/test_practice_resume_ux.py`
  - `tests/test_practice_state.py`
  - `tests/test_stage4_matrix.py`
- **Eliminados (`D`):**
  - `app/data/packs/A1/pack_01/block_01_daily_life.json`
- **Nuevos sin seguimiento (`??`):**
  - `app/data/packs/A1/pack_01/block_01_daily_life_and_tech.json`
  - `static/js/feedback.js`

---



## 2026-12-09 - Captura de demanda de packs, QA de cuenta y aviso diario (v35)

- Cuenta/Aulas: `<details data-extra="cuenta">` cerrado por defecto + indicador visual + copy claro de juego sin cuenta.
- Sesion: estado invitado vs sesion activa (oculta CREAR CUENTA al login, aviso de pendientes solo si hay cola local real).
- Feedback packs: encuesta compacta Si/No + sugerencia breve; POST /api/feedback guarda en BD (`pack_feedback`) con `client_event_id` idempotente; cola offline local y reintento al volver online.
- Admin privado: `GET /api/admin/pack-feedback` protegido por `ADMIN_FEEDBACK_KEY` (header X-Admin-Key o ?key=), no enlazado; resumen Si/No y respuestas recientes.
- Script diario: `scripts/notify_daily_feedback.py` (ultimas 24h, SMTP por env; silencio si 0; error claro si faltan vars).
- PWA install: `static/js/install.js` (beforeinstallprompt/appinstalled/standalone) + boton discreto en header.
- SW: bump `cruciword-static-v35` y precache de `install.js`.
- Env: ADMIN_FEEDBACK_KEY, SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, FEEDBACK_NOTIFY_TO.
