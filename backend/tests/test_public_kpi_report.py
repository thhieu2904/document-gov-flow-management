from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.models import Department, KpiIndicator, KpiPeriod, KpiResult


def test_report_source_requires_secret_and_exports_all_periods_without_user_data(db, monkeypatch):
    monkeypatch.setattr(settings, "public_report_source_token", "source-test-secret")
    department = Department(name="Phòng mẫu")
    db.add(department)
    db.flush()
    indicator = KpiIndicator(number=1, name="Chỉ tiêu mẫu", description="Mô tả mẫu", department_id=department.id)
    db.add(indicator)
    db.flush()
    older = KpiPeriod(month=8, year=2026, name="Tháng 8/2026")
    newer = KpiPeriod(month=9, year=2026, name="Tháng 9/2026")
    db.add_all([older, newer])
    db.flush()
    db.add(KpiResult(
        period_id=older.id,
        indicator_id=indicator.id,
        department_id=department.id,
        percentage=75,
        status="above_68",
        note="Ghi chú đánh giá mẫu",
    ))
    db.commit()

    client = TestClient(app)
    endpoint = "/api/kpi/public-report-snapshot"
    assert client.get(endpoint).status_code == 401
    assert client.get(endpoint, headers={"Authorization": "Bearer wrong"}).status_code == 401
    response = client.get(endpoint, headers={"Authorization": "Bearer source-test-secret"})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    snapshot = response.json()
    assert snapshot["version"] == 1
    assert [item["name"] for item in snapshot["periods"]] == ["Tháng 9/2026", "Tháng 8/2026"]
    assert snapshot["periods"][0]["rows"][0]["status"] == "not_entered"
    assert snapshot["periods"][1]["rows"][0]["percentage"] == 75
    assert snapshot["periods"][1]["summary"]["above_68"] == 1
    assert snapshot["periods"][1]["rows"][0]["note"] == "Ghi chú đánh giá mẫu"
    assert "created_by" not in response.text
    assert "updated_by" not in response.text
    assert "department_id" not in response.text
