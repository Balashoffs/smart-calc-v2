import io
from pathlib import Path

SAMPLE_XLSX = Path(__file__).parent.parent.parent / "input_data/text/xlsx/ЭОМ 1.xlsx"


def test_upload_creates_session(client, auth_headers):
    with open(SAMPLE_XLSX, "rb") as f:
        resp = client.post(
            "/api/specs/sessions",
            files={"file": ("ЭОМ 1.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=auth_headers,
        )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "stage1"
    assert data["id"] is not None


def test_upload_rejects_oversized_file(client, auth_headers):
    big_file = io.BytesIO(b"x" * (21 * 1024 * 1024))  # 21 MB
    resp = client.post(
        "/api/specs/sessions",
        files={"file": ("big.xlsx", big_file, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=auth_headers,
    )
    assert resp.status_code == 422


def test_upload_rejects_wrong_mime(client, auth_headers):
    resp = client.post(
        "/api/specs/sessions",
        files={"file": ("bad.txt", b"hello", "text/plain")},
        headers=auth_headers,
    )
    assert resp.status_code == 422


def test_get_session_raw_md(client, auth_headers):
    with open(SAMPLE_XLSX, "rb") as f:
        resp = client.post(
            "/api/specs/sessions",
            files={"file": ("ЭОМ 1.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=auth_headers,
        )
    assert resp.status_code == 201, f"Upload failed: {resp.text}"
    session_id = resp.json()["id"]
    resp = client.get(f"/api/specs/sessions/{session_id}/md/raw", headers=auth_headers)
    assert resp.status_code == 200
    assert len(resp.json()["content"]) > 0


def test_run_stage2(client, auth_headers):
    with open(SAMPLE_XLSX, "rb") as f:
        resp = client.post(
            "/api/specs/sessions",
            files={"file": ("ЭОМ 1.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=auth_headers,
        )
    assert resp.status_code == 201
    session_id = resp.json()["id"]
    resp = client.post(f"/api/specs/sessions/{session_id}/stage/2", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["status"] in ("stage2", "stage1")


def test_patch_row(client, auth_headers, db, test_user):
    """PATCH /rows/{row_id} updates allowed fields only."""
    from app import models
    from tests.conftest import _create_session_with_row
    session_id, row_id = _create_session_with_row(db, test_user.id)

    resp = client.patch(
        f"/api/specs/sessions/{session_id}/rows/{row_id}",
        json={"name": "Updated Name", "qty": 42},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    row = db.get(models.SpecRow, row_id)
    db.refresh(row)
    assert row.name == "Updated Name"
    assert row.qty == 42


def test_delete_row_renumbers(client, auth_headers, db, test_user):
    """DELETE /rows/{row_id} removes row and renumbers remaining."""
    from app import models
    from tests.conftest import _create_session_with_rows
    session_id, row_ids = _create_session_with_rows(db, test_user.id, 3)

    resp = client.delete(
        f"/api/specs/sessions/{session_id}/rows/{row_ids[0]}",
        headers=auth_headers,
    )
    assert resp.status_code == 200
    remaining = (
        db.query(models.SpecRow)
        .filter(models.SpecRow.session_id == session_id)
        .order_by(models.SpecRow.pos)
        .all()
    )
    assert len(remaining) == 2
    assert [r.pos for r in remaining] == [1, 2]


def test_finish_session(client, auth_headers, db, test_user):
    """POST /finish sets status=done when at stage3."""
    from app import models
    from tests.conftest import _create_session_at_stage3
    session_id = _create_session_at_stage3(db, test_user.id)

    resp = client.post(f"/api/specs/sessions/{session_id}/finish", headers=auth_headers)
    assert resp.status_code == 200
    session = db.get(models.SpecSession, session_id)
    db.refresh(session)
    assert session.status == models.SessionStatus.done


def test_download_md_returns_content(client, auth_headers, db, test_user):
    """GET /download/md returns text/markdown response."""
    from app import models
    from tests.conftest import _create_session_with_clean_md
    session_id = _create_session_with_clean_md(db, test_user.id)

    resp = client.get(f"/api/specs/sessions/{session_id}/download/md", headers=auth_headers)
    assert resp.status_code == 200
    assert "text/markdown" in resp.headers["content-type"]
    assert "attachment" in resp.headers["content-disposition"]
