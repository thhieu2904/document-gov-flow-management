"""Build a local-only preview snapshot from the repository's demo KPI seed data."""

import ast
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = Path(__file__).with_name("preview-report.json")
STATUSES = ("exceeded", "above_98", "above_68", "above_50", "below_50", "not_entered")


def read_literal(path: Path, name: str):
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
            return ast.literal_eval(node.value)
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == name:
            return ast.literal_eval(node.value)
    raise ValueError(f"Missing {name} in {path}")


def status(value):
    if value is None:
        return "not_entered"
    if value >= 100:
        return "exceeded"
    if value >= 98:
        return "above_98"
    if value >= 68:
        return "above_68"
    if value >= 50:
        return "above_50"
    return "below_50"


def period(month, year, indicators, results, previous=False):
    rows = []
    counts = {key: 0 for key in STATUSES}
    for number, name, description in indicators:
        percentage, note = results.get(number, (None, None))
        if previous and percentage is not None:
            percentage = round(percentage * 0.7, 2)
            note = "Ghi chú minh họa của kỳ trước." if number % 4 == 0 else None
        row_status = status(percentage)
        counts[row_status] += 1
        rows.append({
            "number": number, "name": name, "description": description,
            "percentage": percentage, "status": row_status, "note": note,
        })
    return {
        "month": month, "year": year, "name": f"Tháng {month}/{year}",
        "summary": {"total": len(rows), **counts}, "rows": rows,
    }


indicators = read_literal(ROOT / "backend/scripts/seed_kpi_indicators.py", "SEED_INDICATORS")
results = read_literal(ROOT / "backend/scripts/seed_kpi_demo_data.py", "MAY_2026_RESULTS")
snapshot = {
    "version": 1,
    "demo": True,
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "periods": [
        period(5, 2026, indicators, results),
        period(4, 2026, indicators, results, previous=True),
    ],
}
OUTPUT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Built preview with {len(indicators)} indicators per month: {OUTPUT}")
