from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"


@pytest.fixture
def client(test_env: tuple[TestClient, object]) -> TestClient:
    test_client, _ = test_env
    return test_client


def test_root_serves_modular_layout(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    html = response.text
    assert '<html lang="es" data-theme="crema">' in html
    assert "/static/manifest.json" in html
    assert "/static/css/tailwind.css" in html
    assert "/static/css/themes.css" in html
    assert "/static/js/storage.js" in html
    assert "/static/js/classroomPanel.js" in html
    assert "/static/js/theme.js" in html
    assert "/static/js/board.js" in html
    assert "/static/js/app.js" in html
    assert "Papel Crema" in html
    assert "Edición Domingo" in html
    assert "Pizarra Nocturna" in html
    assert "Sin cronómetros. Sin presión. A tu ritmo." in html
    for path in (
        "/static/js/api.js",
        "/static/js/practiceState.js",
        "/static/js/ambientAudioService.js",
        "/static/js/ambientAudioControls.js",
        "/static/js/audio.js",
        "/static/js/board.js",
        "/static/js/keyboard.js",
        "/static/js/packSelector.js",
        "/static/js/feedback.js",
        "/static/js/wordContext.js",
    ):
        assert path in html
    assert html.index('src="/static/js/storage.js"') < html.index(
        'src="/static/js/progressSyncService.js"'
    )
    assert html.index('src="/static/js/progressSyncService.js"') < html.index(
        'src="/static/js/achievementCalculator.js"'
    )
    assert html.index('src="/static/js/achievementCalculator.js"') < html.index(
        'src="/static/js/ambientAudioService.js"'
    )
    assert html.index('src="/static/js/ambientAudioService.js"') < html.index(
        'src="/static/js/ambientAudioControls.js"'
    )
    assert html.index('src="/static/js/ambientAudioControls.js"') < html.index(
        'src="/static/js/postGameSummary.js"'
    )
    assert html.index('src="/static/js/api.js"') < html.index(
        'src="/static/js/practiceState.js"'
    )
    assert html.index('src="/static/js/practiceState.js"') < html.index(
        'src="/static/js/classroomPanel.js"'
    )
    assert html.index('src="/static/js/classroomPanel.js"') < html.index(
        'src="/static/js/app.js"'
    )
    assert html.index('src="/static/js/postGameSummary.js"') < html.index(
        'src="/static/js/board.js"'
    )
    assert html.index('src="/static/js/keyboard.js"') < html.index(
        'src="/static/js/packSelector.js"'
    )
    assert html.index('src="/static/js/packSelector.js"') < html.index(
        'src="/static/js/feedback.js"'
    )
    assert html.index('src="/static/js/feedback.js"') < html.index(
        'src="/static/js/telemetry.js"'
    )
    assert html.index('src="/static/js/telemetry.js"') < html.index(
        'src="/static/js/app.js"'
    )
    assert html.index('src="/static/js/wordContext.js"') < html.index(
        'src="/static/js/board.js"'
    )


def test_manifest_metadata_and_icons(client: TestClient) -> None:
    response = client.get("/static/manifest.json")

    assert response.status_code == 200
    manifest = response.json()
    assert manifest["name"] == "Cruciword"
    assert manifest["short_name"] == "Cruciword"
    assert manifest["display"] == "standalone"
    assert manifest["orientation"] == "any"
    assert manifest["start_url"] == "/"
    assert manifest["scope"] == "/"
    assert manifest["theme_color"].startswith("#")

    icons = manifest["icons"]
    assert any(icon["purpose"] == "maskable" for icon in icons)
    for icon in icons:
        icon_response = client.get(icon["src"])
        assert icon_response.status_code == 200
        assert icon_response.content


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/static/css/tailwind.css", "var(--cw-bg)"),
        ("/static/css/themes.css", "Balsamiq Sans"),
        ("/static/js/storage.js", "cruciword:sync-queue"),
        ("/static/js/progressSyncService.js", "cruciword_progress_v1"),
        ("/static/js/achievementCalculator.js", "CruciAchievementCalculator"),
        ("/static/js/ambientAudioService.js", "CruciAmbientAudio"),
        ("/static/js/ambientAudioControls.js", "data-sound-toggle"),
        ("/static/js/api.js", "flushQueue"),
        ("/static/js/practiceState.js", "window.CruciPractice"),
        ("/static/js/classroomPanel.js", "window.CruciClassrooms"),
        ("/static/js/theme-init.js", "cruciword:theme"),
        ("/static/js/theme.js", "data-theme-choice"),
        ("/static/js/localSpeechService.js", "CruciLocalSpeech"),
        ("/static/js/audio.js", "speech.speak(spokenText(), {"),
        ("/static/js/views.js", "CruciViews"),
        ("/static/js/postGameSummary.js", "data-summary-replay"),
        ("/static/js/board.js", "cruciword:boardchange"),
        ("/static/js/keyboard.js", "data-key-action"),
        ("/static/js/packSelector.js", "data-pack-select"),
        ("/static/js/feedback.js", "CruciFeedback"),
        ("/static/js/telemetry.js", "CruciTelemetry"),
        ("/static/js/wordContext.js", "CruciWordContext"),
        ("/static/js/helpPanel.js", "data-help-toggle"),
        ("/static/js/app.js", "serviceWorker"),
        ("/static/sw.js", "CACHE_NAME"),
        ("/static/icons/icon.svg", "<svg"),
    ],
)
def test_static_assets_are_served(
    client: TestClient, path: str, expected: str
) -> None:
    response = client.get(path)

    assert response.status_code == 200
    assert expected in response.text


@pytest.mark.parametrize(
    "filename",
    [
        "balsamiq-sans-400-latin.woff2",
        "balsamiq-sans-400-latin-ext.woff2",
        "balsamiq-sans-700-latin.woff2",
        "balsamiq-sans-700-latin-ext.woff2",
    ],
)
def test_local_fonts_are_served(client: TestClient, filename: str) -> None:
    response = client.get(f"/static/fonts/{filename}")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("font/woff2")
    assert response.content.startswith(b"wOF2")
    assert (STATIC_DIR / "fonts" / filename).stat().st_size > 0


def test_missing_static_asset_returns_404(client: TestClient) -> None:
    assert client.get("/static/no-existe.css").status_code == 404


def test_themes_apply_60_30_10_and_comic_style(client: TestClient) -> None:
    css = client.get("/static/css/themes.css").text

    for theme in ("crema", "domingo", "pizarra"):
        assert f'[data-theme="{theme}"]' in css
    assert "--cw-bg:" in css
    assert "--cw-cell: #ffffff;" in css
    assert "--cw-cell-ink: #000000;" in css
    assert "--cw-success: #d1fae5;" in css
    assert "--cw-review: #fef3c7;" in css
    assert "border: 2px solid var(--cw-outline);" in css
    assert "box-shadow: 3px 3px 0 var(--cw-shadow);" in css
    assert "min-height: 48px;" in css


def test_service_worker_uses_cache_first_with_offline_shell(client: TestClient) -> None:
    script = client.get("/static/sw.js").text

    assert "cache.addAll(PRECACHE_URLS)" in script
    assert "caches.match(request)" in script
    assert 'url.pathname.indexOf("/api/") === 0' in script
    assert 'request.mode === "navigate"' in script
    assert 'caches.match(OFFLINE_URL)' in script


def test_layout_exposes_keyboard_clue_audio_and_auth_controls(
    client: TestClient,
) -> None:
    html = client.get("/").text

    assert html.count('data-key="') == 26
    assert "".join(re.findall(r'data-key="([A-Z])"', html)) == (
        "QWERTYUIOPASDFGHJKLZXCVBNM"
    )
    assert html.count('data-key-action="') == 3
    for action in ("backspace", "toggle-direction", "check"):
        assert 'data-key-action="' + action + '"' in html
    assert html.count('inputmode="none"') == 2
    for glyph in ("⌫", "⇄", "✓"):
        assert glyph in html
    assert html.count('data-cell-index="') == 16
    assert html.count('class="cw-cell cw-cell--blocked"') == 9
    assert "data-demo-board" in html
    assert "data-board-grid" in html
    assert "data-level-select" in html
    assert "data-source-select" in html
    assert "data-pack-controls" in html
    assert "data-pack-select" in html
    assert "data-block-select" in html
    assert "data-mini-select" in html
    assert "data-pack-status" in html
    assert "data-puzzle-controls" in html
    assert "data-clue-list" in html
    assert "data-check-status" in html
    assert "cuando quieras ver tu avance." in html
    assert "&#x2713;" in html or "?" in html
    assert "data-score-status" in html
    assert "data-clue-text=" in html
    assert "data-clue-definition=" in html
    assert "data-clue-example=" in html
    assert 'data-clue-synonym="drinking container"' in html
    assert 'data-clue-definition="A small container with a handle that you drink from."' in html
    assert "Sinónimo:" in html
    assert "drinking container" in html
    assert "definición y ayuda en inglés" in html
    assert "Escuchar la definición y la ayuda en voz alta" in html
    assert len(re.findall(r"data-clue-audio(?![-\w])", html)) == 1
    assert "data-auth-form" in html
    assert "data-auth-confirm" in html
    assert "data-account-practice" in html
    assert "data-account-level" in html
    assert "data-account-progress" in html
    assert "TU PRÁCTICA GUARDADA" in html
    assert 'id="cw-sync-status"' in html
    assert "data-save-progress" in html
    assert "data-sound-toggle" in html
    assert "cw-sound-icon--muted" in html
    assert "cw-sound-icon--on" in html
    assert "SONIDO SILENCIADO" in html
    assert "Activar efectos de sonido" in html
    assert re.search(r'data-sound-toggle\s+aria-pressed="true"', html) is not None
    assert 'id="cw-summary-dialog"' in html
    assert "data-summary-dialog" in html
    assert 'aria-labelledby="cw-summary-title"' in html
    assert 'aria-describedby="cw-summary-message"' in html
    assert "data-summary-message" in html
    assert "data-summary-score" in html
    assert "data-summary-words" in html
    assert "data-summary-replay" in html
    assert "data-summary-close" in html
    assert "data-share-invite" in html
    assert "data-share-story" in html
    assert "data-share-fallback" in html
    assert "🚪 Invitar a jugar un rato" in html
    assert "☕ Contá cómo te fue" in html
    assert "ESCUCHAR PALABRAS" in html


def test_home_navigation_hint_and_responsive_layout(client: TestClient) -> None:
    html = client.get("/").text
    css = client.get("/static/css/themes.css").text
    theme = client.get("/static/js/theme.js").text
    board = client.get("/static/js/board.js").text

    assert 'id="temas"' in html
    assert 'id="pista-ejemplo"' in html
    assert "data-clue-hint" in html
    assert 'aria-controls="cw-clue-hint"' in html
    assert 'id="cw-clue-hint"' in html
    assert "data-clue-hint-text=" in html
    assert "PEDIR PISTA" in html
    assert "PISTA VISIBLE" not in board
    assert 'hintButton.textContent = "PEDIR PISTA";' in board
    assert ".cw-header__inner" in css
    assert html.index('id="portada-titulo"') < html.index("INSTALAR APP")
    assert html.index("INSTALAR APP") < html.index("cw-header-lead")
    assert html.index("cw-header-lead") < html.index("cw-header-actions")
    assert ".cw-header__top" in css
    assert ".cw-header__install" in css
    assert ".cw-card .cw-title" in css
    assert "font-size: clamp(1.75rem, 10vw, 4.5rem);" in css
    assert "overflow-wrap: normal;" in css
    assert ".cw-demo-tools" in css
    assert 'a[href="#temas"]' in theme
    assert "scrollIntoView" in theme


def test_home_exposes_words_in_context_panel(client: TestClient) -> None:
    html = client.get("/").text

    assert "VER TEMAS" not in html
    assert 'href="#temas"' not in html
    assert "PALABRAS EN CONTEXTO" in html
    assert "data-context-toggle" in html
    assert 'aria-controls="cw-context-panel"' in html
    assert 'id="cw-context-panel"' in html
    assert "data-context-panel" in html
    assert re.search(r"data-context-panel[^>]*\bhidden\b", html) is not None
    assert 'aria-expanded="false"' in html
    assert "data-context-list" in html
    assert "data-context-status" in html
    assert 'aria-labelledby="cw-context-title"' in html


def test_words_in_context_are_local_and_light(client: TestClient) -> None:
    script = client.get("/static/js/wordContext.js").text

    assert "CruciWordContext" in script
    assert "CONTEXT_BY_CLUE" in script
    assert "EMOJI_BY_KEYWORD" in script
    assert "renderInitial" in script
    assert "toggle(false)" in script
    assert "text(clue.example)" in script
    assert "text(clue.clue_text) || text(clue.static_hint)" not in script
    assert "MISSING_EXAMPLE" in script
    assert "Sin oración de ejemplo para esta palabra." in script
    assert "document.createTextNode" in script
    for phrase in (
        "I drink tea from a cup.",
        "I buy bread every day.",
        "The cat sleeps on the sofa.",
    ):
        assert phrase in script
    for emoji in ("☕", "🍞", "🐱", "🍎"):
        assert emoji in script
    assert "fetch(" not in script
    assert "https://" not in script
    assert "<strong>" not in script
    assert "<b>" not in script
    assert "innerHTML" not in script


def test_board_forwards_payload_examples_to_context(client: TestClient) -> None:
    script = client.get("/static/js/board.js").text

    assert "var example = normalizedPart(item.example);" in script
    assert 'clue.setAttribute("data-clue-example", example);' in script
    assert "window.CruciWordContext.render(detail);" in script


def test_board_clues_use_five_column_definition_and_hint(client: TestClient) -> None:
    script = client.get("/static/js/board.js").text
    audio = client.get("/static/js/audio.js").text

    assert "item.definition_en" in script
    assert "clueCopy.textContent = definition;" in script
    assert "resolved.example" in script
    assert "No hay pista para la palabra." in script
    assert "hintMessage(item, { example: example })" in script
    assert script.index("var hint = clueHintText(item);") < script.index(
        "var resolved = {"
    )
    assert "Escucha la definición y fíjate en la palabra activa." not in script
    assert script.count('playAmbient("playClueClick")') == 1
    assert "speech.speak(" in audio
    assert 'button.addEventListener("click"' in audio


def test_layout_exposes_role_aware_classroom_controls(client: TestClient) -> None:
    html = client.get("/").text

    assert "data-role-badge" in html
    assert "data-classrooms-panel" in html
    assert "data-classrooms-intro" in html
    assert "data-classrooms-admin-note" in html
    assert re.search(
        r'<details[^>]*data-classrooms-panel[^>]*>\s*'
        r'<summary[^>]*cw-classrooms__toggle[^>]*>\s*Aulas\s*</summary>',
        html,
    )
    assert '<p class="cw-kicker">Aulas virtuales</p>' not in html
    assert "data-classroom-create" in html
    assert "data-classroom-join" in html
    assert "data-classroom-edit" in html
    assert "data-classroom-list" in html
    assert "data-classroom-status" in html
    assert "data-classroom-detail" in html
    assert "data-classroom-detail-details" in html
    assert "<summary" in html
    assert "data-classrooms-list-details" in html
    assert "data-detail-students" in html
    assert "data-classroom-lists" in html
    assert "data-detail-lists" in html
    assert "data-detail-lists" in html
    assert "data-detail-close" not in html
    assert "CERRAR DETALLE" not in html
    assert "LISTAS ASIGNADAS A ESTA AULA" in html
    assert "CREAR AULA" in html
    assert "UNIRME" in html
    assert "CÓDIGO DEL AULA" in html
    assert "NUEVO CÓDIGO" in html
    assert "Perfil" not in html

    script = client.get("/static/js/classroomPanel.js").text
    assert "Crea una y comparte el código cuando quieras." in script
    assert "Entra con el código que te dio tu docente." in script


def test_css_keyboard_is_touch_friendly_and_fluid(client: TestClient) -> None:
    css = client.get("/static/css/themes.css").text

    assert ".cw-keyboard {" in css
    assert "grid-template-columns: repeat(5, minmax(48px, 1fr));" in css
    assert "grid-template-columns: repeat(10, minmax(48px, 1fr));" in css
    assert "gap: 0.5rem;" in css
    assert "@media (min-width: 640px)" in css
    assert "@media (min-width: 1024px)" in css
    assert "min-height: 48px;" in css
    assert "min-width: 48px;" in css
    assert "touch-action: manipulation;" in css
    assert r".min-h-\[48px\]" in css
    assert r".min-w-\[48px\]" in css
    assert "[hidden]" in css


def test_check_button_is_central_and_prominent(client: TestClient) -> None:
    html = client.get("/").text
    css = client.get("/static/css/themes.css").text

    assert html.count('data-key-action="check"') == 1
    assert "data-check-bar" in html
    assert "COMPROBAR MIS RESPUESTAS" in html
    assert html.count("data-next-mini") == 2
    assert "SIGUIENTE CRUCIGRAMA" in html
    assert 'aria-label="Continuar con otro crucigrama"' in html
    assert 'aria-describedby="cw-check-status"' in html
    assert html.index("data-clue-list") < html.index("data-check-bar")
    assert html.index("data-check-bar") < html.index("data-board-grid")
    assert html.index("data-check-status") < html.index("data-clue-hint")
    assert html.index("data-clue-hint") < html.index("data-clue-audio")
    assert html.index("data-clue-audio") < html.index("data-context-toggle")
    assert html.index("data-check-bar") < html.index("data-check-status")
    assert html.index("data-context-toggle") < html.index("data-next-mini")
    assert html.index("COMPROBAR MIS RESPUESTAS") < html.index("data-check-status")
    assert html.index("data-check-status") < html.index("PEDIR PISTA")
    assert "cw-key--check" not in html
    assert ".cw-check-bar {" in css
    assert ".cw-button--check {" in css
    assert "min-height: 64px;" in css
    assert ".cw-check-button__glyph" in css
    assert ".cw-check-bar .cw-feedback" in css
    assert ".cw-check-bar .cw-button--secondary {" in css


def test_storage_keeps_session_audio_and_sync_queue(client: TestClient) -> None:
    script = client.get("/static/js/storage.js").text

    assert "cruciword:session" in script
    assert "cruciword:telemetry-anon-id" in script
    assert "cruciword:telemetry-anon-queue" in script
    assert "cruciword:telemetry-auth-queue" in script
    assert "getTelemetryQueue" in script
    assert "enqueueTelemetry" in script
    assert "removeTelemetryQueued" in script
    assert "cruciword:classrooms" in script
    assert "cruciword:classroom-word-lists" in script
    assert "cruciword:classroom-progress" in script
    assert "saveClassroomList" in script
    assert "getClassroomDetail" in script
    assert "saveClassroomWordLists" in script
    assert "getWordListCatalog" in script
    assert "getClassroomProgress" in script
    assert "saveClassroomProgress" in script
    assert "clearClassroomProgressCache" in script
    assert "saveClassroomPuzzles" in script
    assert "cruciword:clues-audio" in script
    assert "cruciword_audio_muted" in script
    assert "getAmbientMuted" in script
    assert "setAmbientMuted" in script
    assert "getQueue" in script
    assert "removeQueued" in script


def test_api_client_uses_only_current_backend_endpoints(client: TestClient) -> None:
    script = client.get("/static/js/api.js").text

    assert "/api/auth/register" in script
    assert "/api/auth/login" in script
    assert "/api/users/me" in script
    assert '"/api/classrooms"' in script
    assert '"/api/classrooms/enrolled"' in script
    assert '"/api/classrooms/join"' in script
    assert '"/api/word-lists"' in script
    assert '"/api/classrooms/" + id + "/lists"' in script
    assert '"/api/classrooms/" + id + "/progress"' in script
    assert '"/api/puzzles?classroom_id="' in script
    assert "assignClassroomLists: assignClassroomLists" in script
    assert "unassignClassroomList: unassignClassroomList" in script
    assert "getClassroomProgress: getClassroomProgress" in script
    assert "currentRole" in script
    assert "cruciword:authchange" in script
    assert "data-auth-confirm" in script
    assert "authConfirm" in script
    assert "¡Cuenta creada! Tu sesión quedó activa como " in script
    assert '"/api/puzzles/" + puzzleId + "/progress"' in script
    assert '"/api/puzzles/" + id + "/check"' in script
    assert '"/api/packs"' in script
    assert "loadPuzzles: loadPuzzles" in script
    assert "listPacks: listPacks" in script
    assert "getPackBlock: getPackBlock" in script
    assert "checkPackMini: checkPackMini" in script
    assert "localOnly" in script
    assert "power_mode_used: false" in script
    assert "navigator.onLine" in script
    assert "flushQueue" in script
    assert "syncCompletion" in script
    assert "buildSyncPayload" in script
    assert "flushPending" in script
    assert 'role: "student"' not in script


def test_app_retries_progress_sync_on_startup_and_online(client: TestClient) -> None:
    script = client.get("/static/js/app.js").text

    assert "flushPending" in script
    assert "flushQueue" in script
    assert "CruciTelemetry" in script
    assert "trackAppOpen" in script
    assert 'window.addEventListener("online"' in script
    assert "CruciClassrooms" in script


def test_classroom_panel_is_offline_first_and_role_aware(client: TestClient) -> None:
    script = client.get("/static/js/classroomPanel.js").text

    assert "window.CruciClassrooms" in script
    assert "cruciword:authchange" in script
    assert "isTeacher" in script
    assert "getClassroomList" in script
    assert "saveClassroomDetail" in script
    assert "getClassroomWordLists" in script
    assert "listClassroomLists" in script
    assert "assignClassroomLists" in script
    assert "unassignClassroomList" in script
    assert "listClassroomPuzzles" in script
    assert "getClassroomProgress" in script
    assert "renderGroupProgress" in script
    assert "data-group-progress-summary" in script
    assert "data-progress-refresh" in script
    assert "TU AVANCE EN EL AULA" in script
    assert "aria-valuenow" in script
    assert "store().enqueue" in script
    assert "navigator.onLine" in script
    assert "data-classroom-action" in script
    assert "data-list-action" in script
    assert "PRACTICAR CRUCIGRAMA" in script
    assert "setInterval" not in script
    assert "setTimeout" not in script
    assert "alert(" not in script
    assert "ranking" not in script.lower()
    assert "leaderboard" not in script.lower()


def test_group_progress_ui_is_manual_and_non_punitive(client: TestClient) -> None:
    html = client.get("/").text
    css = client.get("/static/css/themes.css").text

    assert "data-classroom-progress" in html
    assert "data-group-progress-summary" in html
    assert "data-group-progress-status" in html
    assert "ACTUALIZAR PROGRESO" in html
    assert "PROGRESO GRUPAL" in html
    assert "Sin comparaciones individuales" in html
    assert 'role="status"' in html
    assert 'aria-live="polite"' in html
    assert ".cw-classroom-progress" in css
    assert ".cw-progress-list" in css
    assert ".cw-progress-track" in css
    assert ".cw-progress-fill" in css


def test_keyboard_supports_touch_and_physical_input(client: TestClient) -> None:
    script = client.get("/static/js/keyboard.js").text

    assert 'addEventListener("keydown"' in script
    assert "/^[A-Z]$/" in script
    assert "data-key-action" in script
    assert "input, textarea, select, form" in script
    assert "ArrowLeft" in script
    assert "ArrowRight" in script
    assert "toggle-direction" in script
    assert "checkNow" in script
    assert "Tab" in script
    assert "Spacebar" in script
    assert "data-board-grid" in script
    assert "getAnswers: getAnswers" in script
    assert "refresh: refresh" in script
    assert 'document.querySelector("[data-summary-dialog][open]")' in script


def test_practice_picker_keeps_levels_only_and_compact_single_row(client: TestClient) -> None:
    html = client.get("/").text
    css = client.get("/static/css/themes.css").text
    script = client.get("/static/js/packSelector.js").text
    board_script = client.get("/static/js/board.js").text

    assert '<option value="lists">Listas globales</option>' in html
    assert "data-global-list-status" in html
    assert "data-global-list-options" not in html
    assert "data-global-lists" not in html
    assert "data-list-controls" not in html
    for level in ("A1", "A2", "B1", "B2", "C1"):
        assert f'<option value="{level}">{level}</option>' in html
    for category in (
        "Primeras palabras",
        "Hogar y ciudad",
        "Viaje y memoria",
        "Logros y retos",
        "Ideas precisas",
    ):
        assert category not in html
    assert ".cw-demo-filters[data-puzzle-controls]" in css
    assert "grid-template-columns: auto minmax(0, 0.8fr) auto minmax(0, 1.2fr);" in css
    assert "white-space: nowrap;" in css
    assert 'source === "lists"' in script
    assert "loadGlobalLists" in script
    assert "playSelectedGlobalList" in script
    assert "listIdFromSelection" in script
    assert "Elige una lista y pulsa JUGAR AHORA." in script
    assert 'data-global-list-id' in script
    assert '"list:"' in script
    assert "board.querySelectorAll('[data-view-go=\"tablero\"]')" in script
    assert "loadPuzzle(puzzle.id, { skipStaleRecovery: true })" in script
    assert "return playSelectedGlobalList();" not in script
    assert "isLoggedIn" not in script
    assert "cruciword:authchange" not in script
    assert "data-list-controls" not in script
    assert 'puzzleSelect.value.indexOf("list:") === 0' in board_script
    assert "refreshPuzzleSelect" in board_script
    assert "skipStaleRecovery" in board_script


def test_pack_controls_group_fields_in_three_columns(client: TestClient) -> None:
    html = client.get("/").text
    css = client.get("/static/css/themes.css").text

    assert 'class="cw-demo-filters cw-demo-filters--packs" data-pack-controls' in html
    assert html.count('class="cw-demo-field"') == 3
    for field_id in ("cw-pack-select", "cw-block-select", "cw-mini-select"):
        assert f'for="{field_id}"' in html
        assert f'id="{field_id}"' in html
    assert ".cw-demo-filters[data-pack-controls] {" in css
    assert "align-items: end;" in css
    assert "grid-template-columns: minmax(0, 0.85fr) minmax(0, 1fr) minmax(0, 1.25fr);" in css
    assert ".cw-demo-filters[data-pack-controls] .cw-field-label {" in css
    assert "white-space: nowrap;" in css
    assert ".cw-demo-filters[data-pack-controls] [data-pack-status] {" in css
    assert "grid-column: 1 / -1;" in css
    assert ".cw-demo-field {" in css


def test_pack_selector_loads_blocks_and_minis_on_demand(client: TestClient) -> None:
    script = client.get("/static/js/packSelector.js").text

    assert "data-source-select" in script
    assert "data-pack-controls" in script
    assert "data-puzzle-controls" in script
    assert "listPacks" in script
    assert "getPackBlock" in script
    assert "loadPackMini" in script
    assert "blockRequest" in script
    assert "state.packsLoaded" in script
    assert 'querySelectorAll("[data-next-mini]")' in script
    assert "hidden" in script
    assert "navigator.onLine" not in script


def test_audio_uses_local_speech_service_only(client: TestClient) -> None:
    script = client.get("/static/js/audio.js").text
    service = client.get("/static/js/localSpeechService.js").text

    assert "CruciLocalSpeech" in script
    assert 'speech.speak(spokenText(), {' in script
    assert 'rate: "normal"' in script
    assert "data-clue-audio" in script
    assert "addEventListener(\"click\"" in script
    assert "setAudio(true)" in script
    assert "SpeechSynthesisUtterance" in service
    assert '"en-US"' in service
    assert '"en-GB"' in service
    assert "normal: 0.85" in service
    assert "slow: 0.65" in service


def test_audio_help_and_failure_status_are_accessible(client: TestClient) -> None:
    html = client.get("/").text
    css = client.get("/static/css/themes.css").text
    audio = client.get("/static/js/audio.js").text
    service = client.get("/static/js/localSpeechService.js").text

    assert "¿No se escucha la voz en inglés sin conexión?" in html
    assert "data-audio-help" in html
    assert 'data-audio-status' in html
    assert 'aria-live="polite"' in html
    assert "Salida de texto a voz (TTS)" in html
    assert "English (United States)" in html
    assert "English (United Kingdom)" in html
    assert (
        "Después de instalar el paquete de voz en inglés, cerrá por completo el navegador "
        "y volvé a abrirlo. Si aún no detecta la voz, reiniciá el equipo." in html
    )
    assert "La voz se activa solo cuando tocás ESCUCHAR PISTA." in html
    assert ".cw-audio-help" in css
    assert ".cw-audio-status" in css
    assert "voiceschanged" in service
    assert "No se pudo iniciar la voz" in audio
    assert "data-audio-warning" in audio


def test_compact_feedback_control_is_local_accessible_and_non_sensitive(
    client: TestClient,
) -> None:
    html = client.get("/").text
    css = client.get("/static/css/themes.css").text
    script = client.get("/static/js/feedback.js").text
    storage = client.get("/static/js/storage.js").text

    assert "data-feedback-control" in html
    assert "data-feedback-toggle" in html
    assert "¿Notás que algún nivel o pack tiene pocas palabras o sentís que falta algún tema para jugar seguido?" in html
    assert 'data-feedback-option="yes"' in html
    assert 'data-feedback-option="no"' in html
    assert "No, así está bien" in html
    assert "¿Qué pack te quedó corto o qué tema sumarías?" in html
    assert "data-feedback-suggestion" in html
    assert "data-feedback-send" in html
    assert "data-feedback-status" in html
    assert 'role="status"' in html
    assert 'aria-live="polite"' in html
    assert "Perfil" not in html
    assert html.count("data-feedback-control") == 1

    assert ".cw-feedback-control" in css
    assert ".cw-feedback-toggle" in css
    assert ".cw-feedback-option" in css
    assert "min-height: 48px;" in css

    assert "window.CruciFeedback" in script
    assert "flushPending" in script
    assert "/api/feedback" in script
    assert "client_event_id" in script
    assert "Gracias" in script
    assert "localStorage" not in script
    assert "XMLHttpRequest" not in script
    assert "sendBeacon" not in script

    assert "cruciword:feedback" in storage
    assert "feedbackQueue" in storage
    assert "enqueueFeedback" in storage
    assert "getFeedbackQueue" in storage


def test_ambient_sound_control_is_accessible_and_local(client: TestClient) -> None:
    css = client.get("/static/css/themes.css").text
    service = client.get("/static/js/ambientAudioService.js").text
    controls = client.get("/static/js/ambientAudioControls.js").text

    assert ".cw-header-actions" in css
    assert ".cw-sound-toggle" in css
    assert "min-height: 48px;" in css
    assert "[hidden]" in css
    assert "AudioContext" in service
    assert "createOscillator" in service
    assert "new Oscillator" not in service
    assert "fetch(" not in service
    assert "addEventListener(\"click\"" in controls
    assert "setMuted" in controls


def test_service_worker_precaches_new_frontend_modules(client: TestClient) -> None:
    script = client.get("/static/sw.js").text

    assert "cruciword-static-v61" in script
    for path in (
        "storage.js",
        "api.js",
        "classroomPanel.js",
        "progressSyncService.js",
        "achievementCalculator.js",
        "ambientAudioService.js",
        "ambientAudioControls.js",
        "theme-init.js",
        "theme.js",
        "localSpeechService.js",
        "audio.js",
        "views.js",
        "postGameSummary.js",
        "grid-engine.js",
        "wordContext.js",
        "helpPanel.js",
        "board.js",
        "navigation.js",
        "keyboard.js",
        "packSelector.js",
        "feedback.js",
        "telemetry.js",
        "install.js",
        "app.js",
    ):
        assert f"/static/js/{path}" in script


def test_service_worker_precache_assets_exist_and_cover_frontend(
    client: TestClient,
) -> None:
    script = client.get("/static/sw.js").text
    block = re.search(r"var PRECACHE_URLS = \[(.*?)\];", script, re.DOTALL)
    assert block is not None

    assert "OFFLINE_URL" in block.group(1)
    paths = re.findall(r'"(/static/[^"]+)"', block.group(1))
    for path in paths:
        assert client.get(path).status_code == 200

    precached = set(paths)
    modules = {
        f"/static/js/{path.name}"
        for path in (STATIC_DIR / "js").glob("*.js")
        if path.name != "sw.js"
    }
    assert modules <= precached


def test_service_worker_is_served_at_root_with_allowed_scope(
    client: TestClient,
) -> None:
    script = client.get("/sw.js")
    app = client.get("/static/js/app.js").text

    assert script.status_code == 200
    assert script.headers["service-worker-allowed"] == "/"
    assert script.headers["content-type"].startswith("application/javascript")
    assert "cruciword-static-v61" in script.text
    assert '.register("/sw.js", { scope: "/" })' in app


def test_no_external_runtime_sources(client: TestClient) -> None:
    assets = (
        "/",
        "/static/css/themes.css",
        "/static/js/storage.js",
        "/static/js/progressSyncService.js",
        "/static/js/achievementCalculator.js",
        "/static/js/api.js",
        "/static/js/classroomPanel.js",
        "/static/js/theme.js",
        "/static/js/ambientAudioService.js",
        "/static/js/ambientAudioControls.js",
        "/static/js/localSpeechService.js",
        "/static/js/audio.js",
        "/static/js/postGameSummary.js",
        "/static/js/board.js",
        "/static/js/keyboard.js",
        "/static/js/packSelector.js",
        "/static/js/feedback.js",
        "/static/js/wordContext.js",
        "/static/js/app.js",
        "/static/sw.js",
        "/static/manifest.json",
    )

    for asset in assets:
        assert "https://" not in client.get(asset).text


def test_level_selector_and_dynamic_board_are_rendered(client: TestClient) -> None:
    html = client.get("/").text

    for level in ("A1", "A2", "B1", "B2", "C1"):
        assert f'value="{level}"' in html
    assert "--cw-grid-cols: 5" in html
    assert 'data-focus-clue="1_down"' in html
    assert 'data-focus-clue="2_down"' in html
    assert 'data-focus-clue="5_across"' in html
    assert "Tu mejor marca" in html


def test_board_client_uses_check_and_letter_feedback(client: TestClient) -> None:
    script = client.get("/static/js/board.js").text

    assert "checkAnswers" in script
    assert "cw-cell--correct" in script
    assert "cw-cell--review" in script
    assert "cw-cell--attention" in script
    assert "clearFeedback" in script
    assert '"cruciword:boardchange"' in script
    assert "scheduleCheck" not in script
    assert "saveProgress" in script
    assert "getAnswers: getAnswers" in script
    assert "loadPuzzle" in script
    assert "loadPackMini" in script
    assert "checkPackMini" in script
    assert "getPuzzleId" in script
    assert "packContext" in script
    assert "showSummaryIfNeeded" in script
    assert "registerHintUse" in script
    assert "startedAt" in script
    assert "elapsedSeconds" in script
    assert "Date.now()" in script


def test_achievement_and_progress_modules_are_offline_first(client: TestClient) -> None:
    calculator = client.get("/static/js/achievementCalculator.js").text
    sync = client.get("/static/js/progressSyncService.js").text
    board = client.get("/static/js/board.js").text
    audio = client.get("/static/js/audio.js").text

    assert "basePoints: 100" in calculator
    assert "hintPenalty: 5" in calculator
    assert "floorPoints: 70" in calculator
    assert "cruciword_progress_v1" in sync
    assert "syncState" in sync
    assert "synced" in sync
    assert "eventId" in sync
    assert "achievementScore" in sync
    assert "learnedWords" in sync
    assert "hintMetrics" in sync
    assert "fetch(" not in sync
    assert "showSummaryIfNeeded(result)" in board
    assert "buildSyncPayload" in board
    assert "cruciword:hintused" in board
    assert "cruciword:hintused" in audio
    assert "setInterval" not in board
    assert "window.setTimeout" in board
    assert "setTimeout" not in sync


def test_summary_dialog_uses_high_contrast_touch_friendly_styles(client: TestClient) -> None:
    css = client.get("/static/css/themes.css").text

    assert ".cw-summary {" in css
    assert ".cw-summary::backdrop" in css
    assert ".cw-summary__words li" in css
    assert ".cw-summary__shares" in css
    assert ".cw-summary__share" in css
    assert ".cw-summary__fallback" in css
    assert ".cw-button--secondary" in css
    assert "min-height: 48px;" in css
    assert "min-width: 48px;" in css


def test_classroom_css_uses_comic_tokens_and_touch_targets(client: TestClient) -> None:
    css = client.get("/static/css/themes.css").text

    for selector in (
        ".cw-role-badge",
        ".cw-auth-confirm",
        ".cw-account-summary",
        ".cw-account-summary__title",
        ".cw-account-summary__level",
        ".cw-account-summary__progress",
        ".cw-classrooms",
        ".cw-classrooms__toggle",
        ".cw-classrooms__body",
        ".cw-classrooms__forms",
        ".cw-classroom-form",
        ".cw-classroom-card",
        ".cw-classroom-code",
        ".cw-classroom-actions",
        ".cw-classroom-status--archived",
        ".cw-classroom-detail__meta",
        ".cw-classroom-lists",
        ".cw-classroom-assign",
        ".cw-classroom-option",
        ".cw-classroom-list-card",
    ):
        assert selector in css
    assert "background-color: var(--cw-cell);" in css
    assert "color: var(--cw-cell-ink);" in css
    assert "border: 2px solid var(--cw-outline);" in css
    assert "min-height: 48px;" in css
    assert "[hidden]" in css


def _token(source: str, name: str) -> str:
    match = re.search(
        r"--" + re.escape(name) + r":\s*(#[0-9a-fA-F]{6})\s*;",
        source,
    )
    assert match is not None
    return match.group(1).lower()


def _rgb(color: str) -> tuple[float, float, float]:
    return tuple(int(color[index : index + 2], 16) / 255 for index in (1, 3, 5))


def _luminance(color: str) -> float:
    channels = []
    for value in _rgb(color):
        channels.append(value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4)
    red, green, blue = channels
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast(first: str, second: str) -> float:
    light = max(_luminance(first), _luminance(second))
    dark = min(_luminance(first), _luminance(second))
    return (light + 0.05) / (dark + 0.05)


def test_check_feedback_tokens_meet_aaa_contrast(client: TestClient) -> None:
    css = client.get("/static/css/themes.css").text
    dark = css.split('[data-theme="pizarra"]', 1)[1].split("}", 1)[0]

    success = _token(css, "cw-success")
    success_ink = _token(css, "cw-success-contrast")
    light_success_ink = _token(css, "cw-success-text")
    review = _token(css, "cw-review")
    review_ink = _token(css, "cw-review-contrast")
    dark_success_ink = _token(dark, "cw-success-text")
    dark_card = _token(dark, "cw-card")

    assert success == "#d1fae5"
    assert success_ink == "#064e3b"
    assert review == "#fef3c7"
    assert review_ink == "#78350f"
    assert _contrast(success, success_ink) >= 7
    assert _contrast(review, review_ink) >= 7
    assert _contrast(light_success_ink, "#fffcf2") >= 7
    assert _contrast(dark_success_ink, dark_card) >= 7
    assert ".cw-cell--correct" in css
    assert ".cw-cell--review" in css
    assert ".cw-feedback--review" in css
    assert ".cw-cell--attention" in css


def test_frontend_exposes_portada_tablero_and_resumen_views(
    client: TestClient,
) -> None:
    html = client.get("/").text

    assert "data-view-root" in html
    assert 'data-view="portada"' in html
    assert html.count('data-view-panel="') == 3
    for view in ("portada", "tablero", "resumen"):
        assert 'data-view-panel="' + view + '"' in html
    assert html.index('data-view-panel="portada"') < html.index(
        'data-view-panel="tablero"'
    )
    assert html.index('data-view-panel="tablero"') < html.index(
        'data-view-panel="resumen"'
    )
    tablero = re.search(r'<section[^>]*data-view-panel="tablero"[^>]*>', html)
    resumen = re.search(r'<section[^>]*data-view-panel="resumen"[^>]*>', html)
    portada = re.search(r'<section[^>]*data-view-panel="portada"[^>]*>', html)
    assert tablero is not None and "hidden" in tablero.group(0)
    assert resumen is not None and "hidden" in resumen.group(0)
    assert portada is not None and "hidden" not in portada.group(0)
    assert 'data-view-go="tablero"' in html
    assert 'data-view-go="portada"' in html
    assert "data-next-mini" in html
    assert "data-summary-view" in html
    assert 'data-extra="cuenta"' in html
    assert "/static/js/views.js" in html


def test_views_module_switches_exclusive_panels(client: TestClient) -> None:
    script = client.get("/static/js/views.js").text

    assert "window.CruciViews" in script
    assert "data-view-root" in script
    assert "data-view-panel" in script
    assert "data-view-go" in script
    assert "cruciword:viewchange" in script
    assert "CustomEvent" in script
    assert "hidden" in script
    assert "preventScroll" in script
    assert "https://" not in script


def test_inline_icons_are_local_and_decorative(client: TestClient) -> None:
    html = client.get("/").text

    assert "<svg" in html
    assert "cw-dogear" in html
    assert "cw-icon--chevron" in html
    assert 'aria-hidden="true"' in html
    assert 'focusable="false"' in html
    assert "currentColor" in html


def test_summary_uses_the_view_switcher_without_losing_hooks(
    client: TestClient,
) -> None:
    script = client.get("/static/js/postGameSummary.js").text

    assert "CruciViews" in script
    assert "cruciword:viewchange" in script
    assert 'views.show("resumen")' in script
    assert 'views.show("tablero")' in script
