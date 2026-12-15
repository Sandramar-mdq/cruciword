from __future__ import annotations

from fastapi.testclient import TestClient


def test_header_session_bar_and_role_blocks_present(test_env: tuple[TestClient, object]) -> None:
    client, _ = test_env
    html = client.get("/").text

    assert 'data-session-bar' in html
    assert 'data-session-bar-text' in html
    assert 'Modo invitado' in html

    # auth/account block
    assert 'data-auth-fields' in html
    assert 'data-account-delete' in html
    assert 'data-teacher-code-form' in html
    assert 'data-teacher-code-status' in html

    # classrooms admin note + admin panel
    assert 'data-classrooms-admin-note' in html
    assert 'data-admin-panel' in html
    assert 'data-admin-refresh-metrics' in html
    assert 'data-admin-user-form' in html
    assert 'data-admin-user-filter' in html
    assert 'data-admin-generate-code' in html
    assert 'data-admin-list-form' in html

    # no "Perfil" wording
    assert 'Perfil' not in html


def test_frontend_scripts_expose_block_c_hooks(test_env: tuple[TestClient, object]) -> None:
    client, _ = test_env
    api_js = client.get('/static/js/api.js').text
    classroom_js = client.get('/static/js/classroomPanel.js').text
    admin_js = client.get('/static/js/adminPanel.js').text
    practice_js = client.get('/static/js/practiceState.js').text
    css = client.get('/static/css/themes.css').text

    assert 'function sessionBarText()' in api_js
    assert 'Modo invitado' in api_js
    assert 'Sin aula' in api_js
    assert 'Aulas: " + countText' in api_js
    assert 'setActiveClassroom' in api_js
    assert 'setTeacherClassroomCount' in api_js
    assert '/api/users/me/teacher-code/redeem' in api_js
    assert "request(\"/api/users/me\", { method: \"DELETE\" })" in api_js
    assert 'data-auth-fields' in api_js

    assert 'SALIR DEL AULA' in classroom_js
    assert 'DAR DE BAJA' in classroom_js
    assert 'removeClassroomStudent' in classroom_js
    assert 'leaveClassroom' in classroom_js
    assert 'notifySession()' in classroom_js
    assert "isTeacher(state.role)" in classroom_js
    assert "isStudent(state.role)" in classroom_js

    assert 'data-admin-panel' in admin_js
    assert '/api/admin/metrics' in admin_js
    assert '/api/admin/users' in admin_js
    assert '/api/admin/teacher-codes' in admin_js
    assert '/api/admin/word-lists' in admin_js

    # student-only personal practice summary
    assert "role !== \"student\"" in practice_js

    assert '.cw-session-bar' in css
