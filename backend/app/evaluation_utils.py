from decimal import Decimal
from typing import Any
from fastapi import HTTPException


CRITERIA_GROUPS: dict[int, dict[str, str]] = {
    1: {
        "label": "Nhóm 1 — Hỗ trợ, thường xuyên, đơn giản",
        "description": "Công việc đơn giản, thực hiện thường xuyên, có tính lặp lại và có mẫu hoặc cách thực hiện rõ ràng.",
    },
    2: {
        "label": "Nhóm 2 — Chuyên môn, nghiệp vụ có quy trình",
        "description": "Công việc có yêu cầu chuyên môn/nghiệp vụ và đã có quy định, quy trình hoặc hướng dẫn thực hiện rõ ràng.",
    },
    3: {
        "label": "Nhóm 3 — Phức tạp, cần nghiên cứu và xử lý",
        "description": "Công việc phát sinh tình huống phức tạp, chưa có hướng dẫn cụ thể, cần nghiên cứu, phân tích và chủ động đề xuất phương án.",
    },
    4: {
        "label": "Nhóm 4 — Mới, chiến lược hoặc phức tạp cao",
        "description": "Công việc mới, chiến lược, liên ngành, phạm vi ảnh hưởng hoặc trách nhiệm cao; gồm xây dựng/thẩm định văn bản quy phạm pháp luật hoặc nhiệm vụ tương đương.",
    },
}

QUALITY_LEVELS: dict[str, dict[str, Any]] = {
    "excellent": {"label": "Xuất sắc", "score": Decimal("1.00")},
    "good": {"label": "Tốt", "score": Decimal("0.90")},
    "completed": {"label": "Hoàn thành", "score": Decimal("0.80")},
    "not_met_1": {"label": "Chưa đạt lần 1", "score": Decimal("0.75")},
    "not_met_2": {"label": "Chưa đạt lần 2", "score": Decimal("0.50")},
    "not_met_3": {"label": "Chưa đạt lần 3", "score": Decimal("0.25")},
    "not_met_4_or_incomplete": {"label": "Chưa đạt lần 4 / Chưa hoàn thành", "score": Decimal("0.00")},
}

PROGRESS_LEVELS: dict[str, dict[str, Any]] = {
    "excellent": {"label": "Xuất sắc", "score": Decimal("1.00")},
    "good": {"label": "Tốt", "score": Decimal("0.90")},
    "late_1": {"label": "Chậm lần 1", "score": Decimal("0.75")},
    "late_2": {"label": "Chậm lần 2", "score": Decimal("0.50")},
    "late_3": {"label": "Chậm lần 3", "score": Decimal("0.25")},
    "late_4_or_incomplete": {"label": "Chậm lần 4 / Chưa hoàn thành", "score": Decimal("0.00")},
}


def get_criteria_group_info(group: int) -> dict[str, str]:
    if group not in CRITERIA_GROUPS:
        raise HTTPException(status_code=400, detail=f"Nhóm chỉ tiêu không hợp lệ: {group}. Phải từ 1 đến 4.")
    return CRITERIA_GROUPS[group]


def get_quality_score(level: str) -> Decimal:
    if level not in QUALITY_LEVELS:
        raise HTTPException(status_code=400, detail=f"Mức chất lượng không hợp lệ: '{level}'.")
    return QUALITY_LEVELS[level]["score"]


def get_quality_label(level: str) -> str:
    if level not in QUALITY_LEVELS:
        raise HTTPException(status_code=400, detail=f"Mức chất lượng không hợp lệ: '{level}'.")
    return QUALITY_LEVELS[level]["label"]


def get_progress_score(level: str) -> Decimal:
    if level not in PROGRESS_LEVELS:
        raise HTTPException(status_code=400, detail=f"Mức tiến độ không hợp lệ: '{level}'.")
    return PROGRESS_LEVELS[level]["score"]


def get_progress_label(level: str) -> str:
    if level not in PROGRESS_LEVELS:
        raise HTTPException(status_code=400, detail=f"Mức tiến độ không hợp lệ: '{level}'.")
    return PROGRESS_LEVELS[level]["label"]


def clean_note(note: str | None) -> str:
    cleaned = (note or "").strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="Nhận xét đánh giá không được để trống")
    if len(cleaned) > 4000:
        raise HTTPException(status_code=400, detail="Nhận xét đánh giá không được vượt quá 4.000 ký tự")
    return cleaned


def serialize_evaluation(evaluation: Any) -> dict[str, Any]:
    group_info = CRITERIA_GROUPS.get(evaluation.criteria_group, {"label": f"Nhóm {evaluation.criteria_group}", "description": ""})
    quality_info = QUALITY_LEVELS.get(evaluation.quality_level, {"label": evaluation.quality_level, "score": evaluation.quality_score})
    progress_info = PROGRESS_LEVELS.get(evaluation.progress_level, {"label": evaluation.progress_level, "score": evaluation.progress_score})

    evaluator_name = None
    if evaluation.evaluator:
        evaluator_name = evaluation.evaluator.full_name
    elif evaluation.evaluated_by is None:
        evaluator_name = None

    updater_name = None
    if evaluation.updater:
        updater_name = evaluation.updater.full_name
    elif evaluation.updated_by is None:
        updater_name = None

    # Convert Decimal scores to float for JSON output
    q_score = float(evaluation.quality_score) if evaluation.quality_score is not None else float(quality_info["score"])
    p_score = float(evaluation.progress_score) if evaluation.progress_score is not None else float(progress_info["score"])

    return {
        "id": evaluation.id,
        "assignment_id": evaluation.assignment_id,
        "criteria_group": evaluation.criteria_group,
        "criteria_group_label": group_info["label"],
        "criteria_group_description": group_info["description"],
        "quality_level": evaluation.quality_level,
        "quality_label": quality_info["label"],
        "quality_score": q_score,
        "progress_level": evaluation.progress_level,
        "progress_label": progress_info["label"],
        "progress_score": p_score,
        "note": evaluation.note,
        "evaluated_by": evaluation.evaluated_by,
        "evaluated_by_name": evaluator_name,
        "updated_by": evaluation.updated_by,
        "updated_by_name": updater_name,
        "evaluated_at": evaluation.evaluated_at,
        "updated_at": evaluation.updated_at,
        "assignee_id_snapshot": evaluation.assignee_id_snapshot,
        "assignee_name_snapshot": evaluation.assignee_name_snapshot,
        "department_id_snapshot": evaluation.department_id_snapshot,
        "department_name_snapshot": evaluation.department_name_snapshot,
    }
