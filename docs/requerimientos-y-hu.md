# CruciWord — Requerimientos e Historias de Usuario (Etapa 15)

## 1. Propósito y espíritu del producto
CruciWord es una aplicación web progresiva (PWA) pensada como un pasatiempo calmo, amable y sin presión para memorizar vocabulario en inglés a su propio ritmo, apta para distintas edades y niveles de comodidad tecnológica.

- **Estilo no punitivo:** sin cronómetros, cuentas regresivas, alertas agresivas ni castigos por errores.
- **Zero-cost y sin IA en tiempo de ejecución:** funcionamiento con herramientas gratuitas/open-source, motor local de generación de crucigramas y sin llamadas a APIs externas de IA en runtime.
- **Offline-first:** soporte PWA con caché versionado mediante Service Worker.
- **Reglas de interfaz y terminología:**
  - Mantener las **3 vistas principales**.
  - Conservar `inputmode="none"` en **2 ocurrencias**.
  - Respetar los 3 temas visuales (*Papel crema*, *Edición domingo*, *Pizarra nocturna*).
  - **No usar la palabra "Perfil"** en la interfaz.
  - Evitar enfoques escolares rígidos o referencias a pérdida de memoria en mensajes visibles.

---

## 2. Requerimientos funcionales y de dominio (Etapa 15)

### RF-01 — Roles y visibilidad de sesión
- El sistema distingue roles de usuario (`student`, `teacher`, `admin`).
- La interfaz muestra con claridad el rol activo y los accesos habilitados dentro de las 3 vistas principales, sin usar la palabra *"Perfil"*.

### RF-02 — Registro y habilitación controlada de `teacher`
- El registro abierto asigna por defecto el rol `student`.
- El alta o promoción al rol `teacher` ocurre mediante un mecanismo administrativo controlado (por ejemplo, gestión administrativa / flujo protegido por `ADMIN_FEEDBACK_KEY`), nunca por autoasignación abierta.

### RF-03 — Gestión de aulas (`teacher`) y límites de capacidad
- Un usuario con rol `teacher` puede crear aulas con un código de invitación y consultar las aulas que administra.
- **Límite de aulas por docente:** máximo **5 aulas** por `teacher`.
- **Límite de alumnos por aula:** máximo **10 alumnos** por aula.
- Cuando se alcanza un tope o se ingresa un código inválido, el sistema responde con un mensaje claro y no punitivo, sin romper el flujo.

### RF-04 — Listas de palabras y generación local (`teacher`)
- Un `teacher` puede cargar o editar una lista de palabras (palabra + pista) asociada a su aula.
- Los crucigramas se generan usando el motor local existente (sin IA externa ni costo en runtime) y quedan disponibles para el aula.

### RF-05 — Ingreso al aula, resolución y telemetría (`student`)
- Un `student` puede unirse a un aula mediante el código de invitación mientras el aula no haya alcanzado el tope de 10 alumnos.
- El alumno de aula puede ver y resolver los crucigramas de su aula a su propio ritmo.
- Al resolver crucigramas en el contexto del aula, se envía telemetría autenticada vinculada con `classroom_id`.

### RF-06 — Práctica independiente (`student` sin aula)
- Un `student` sin aula asignada puede navegar las 3 vistas principales y practicar con los packs/bloques disponibles sin bloqueos ni mensajes de error por no pertenecer a un aula.

---

## 3. Requerimientos no funcionales y técnicos
- **Stack:** Python, FastAPI, SQLAlchemy, Alembic (SQLite en local; PostgreSQL en Neon para despliegue en Render), Jinja2, Tailwind CSS / CSS propio, Vanilla JavaScript, Web Speech API y Web Audio API.
- **Verificación:** validación con `node --check` en JS, `python -m ruff check .` y `python -m pytest -q`.
- **Higiene de repositorio:** no versionar bases locales (`cruciword.db`), cachés (`__pycache__`) ni secretos/claves reales.

---

## 4. Historias de Usuario (Etapa 15)

### HU-01 — Habilitación controlada de rol docente
- **Como** administrador (`admin`),
- **quiero** crear o promover cuentas al rol `teacher` mediante el mecanismo administrativo protegido,
- **para** habilitar docentes de forma controlada manteniendo el registro público en `student`.
- **Criterios de aceptación:**
  - Dado que un visitante se registra por la vía abierta, cuando completa el alta, entonces su rol asignado por defecto es `student`.
  - Dado que se intenta asignar o promover a `teacher` sin autorización administrativa válida, cuando se ejecuta la acción, entonces es rechazada.
  - Dado que un usuario inicia sesión, cuando observa la interfaz, entonces se informa su rol activo y sus accesos sin usar la palabra *"Perfil"*.

### HU-02 — Creación de aulas y respeto de topes
- **Como** docente (`teacher`),
- **quiero** crear aulas con código de invitación y ver mis aulas,
- **para** organizar grupos de práctica de vocabulario respetando los límites del sistema.
- **Criterios de aceptación:**
  - Dado que un `teacher` tiene menos de 5 aulas, cuando crea un aula, entonces el aula se guarda con código de invitación y figura en su listado.
  - Dado que un `teacher` ya tiene 5 aulas, cuando intenta crear una sexta, entonces el sistema lo impide con un mensaje claro y no punitivo.
  - Dado que un aula ya tiene 10 alumnos, cuando un undécimo alumno intenta unirse con el código, entonces el sistema lo impide con un mensaje claro y no punitivo.

### HU-03 — Carga de lista de palabras y generación de crucigrama
- **Como** docente (`teacher`),
- **quiero** cargar o editar una lista de palabras (palabra + pista) para mi aula y generar crucigramas con el motor local,
- **para** brindar ejercicios de vocabulario a mi clase sin costos ni IA externa.
- **Criterios de aceptación:**
  - Dado que un `teacher` selecciona su aula, cuando carga o edita palabras con pistas y solicita generar el crucigrama, entonces el motor local crea el crucigrama sin llamadas a APIs externas de IA.
  - Dado que el crucigrama se genera para el aula, cuando los alumnos de esa aula ingresan, entonces lo ven disponible para resolver.

### HU-04 — Ingreso de alumno a aula y registro de telemetría
- **Como** alumno (`student`),
- **quiero** unirme a un aula mediante un código de invitación y resolver sus crucigramas a mi ritmo,
- **para** practicar vocabulario de mi clase con registro de actividad vinculada al aula.
- **Criterios de aceptación:**
  - Dado que un `student` ingresa un código de invitación válido de un aula con cupo disponible (< 10 alumnos), cuando confirma el ingreso, entonces queda asociado a esa aula.
  - Dado que el `student` resuelve un crucigrama del aula, cuando se envía la telemetría autenticada, entonces queda registrada con el `classroom_id` correspondiente y sin cronómetros ni evaluaciones punitivas.

### HU-05 — Uso autónomo del estudiante independiente
- **Como** estudiante independiente (`student` sin aula),
- **quiero** navegar las 3 vistas principales y resolver packs o prácticas disponibles,
- **para** memorizar vocabulario en inglés por mi cuenta sin depender de un aula.
- **Criterios de aceptación:**
  - Dado que un `student` no pertenece a ningún aula, cuando navega por las 3 vistas principales e inicia una práctica libre, entonces puede jugar y avanzar sin errores ni mensajes rotos.

---

## 5. Fuera de alcance en Etapa 15 (Futuro / Post-despliegue)
Estos puntos **no** forman parte del criterio de aceptación ni de bloqueo de la Etapa 15:
- **Nuevos tipos de juegos** distintos de los crucigramas de vocabulario.
- **Monetización**, planes de pago, suscripciones o pasarelas comerciales.
- **Categoría y packs iniciales de vocabulario básico** (colores, días de la semana, meses, números, partes del cuerpo, familia, posiciones, adjetivos y pronombres), previstos para cargarse y probarse como escenario funcional **después** del despliegue en Render + Neon.
- **Gestión avanzada de bajas o ciclo de vida** de aulas o alumnos si no forma parte del alcance cerrado de esta etapa (se documenta como hallazgo/mejora si se observa su ausencia durante QA).