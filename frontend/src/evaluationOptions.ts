import type { CriteriaGroup, ProgressLevel, QualityLevel } from "./types";

export interface CriteriaGroupOption {
  value: CriteriaGroup;
  label: string;
  description: string;
}

export interface QualityOption {
  value: QualityLevel;
  label: string;
  score: number;
  displayLabel: string;
}

export interface ProgressOption {
  value: ProgressLevel;
  label: string;
  score: number;
  displayLabel: string;
}

export function formatScore(score: number): string {
  return score.toLocaleString("vi-VN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export const CRITERIA_GROUP_OPTIONS: CriteriaGroupOption[] = [
  {
    value: 1,
    label: "Nhóm 1 — Hỗ trợ, thường xuyên, đơn giản",
    description: "Công việc đơn giản, thực hiện thường xuyên, có tính lặp lại và có mẫu hoặc cách thực hiện rõ ràng.",
  },
  {
    value: 2,
    label: "Nhóm 2 — Chuyên môn, nghiệp vụ có quy trình",
    description: "Công việc có yêu cầu chuyên môn/nghiệp vụ và đã có quy định, quy trình hoặc hướng dẫn thực hiện rõ ràng.",
  },
  {
    value: 3,
    label: "Nhóm 3 — Phức tạp, cần nghiên cứu và xử lý",
    description: "Công việc phát sinh tình huống phức tạp, chưa có hướng dẫn cụ thể, cần nghiên cứu, phân tích và chủ động đề xuất phương án.",
  },
  {
    value: 4,
    label: "Nhóm 4 — Mới, chiến lược hoặc phức tạp cao",
    description: "Công việc mới, chiến lược, liên ngành, phạm vi ảnh hưởng hoặc trách nhiệm cao; gồm xây dựng/thẩm định văn bản quy phạm pháp luật hoặc nhiệm vụ tương đương.",
  },
];

export const QUALITY_OPTIONS: QualityOption[] = [
  { value: "excellent", label: "Xuất sắc", score: 1.0, displayLabel: "Xuất sắc — 1,00" },
  { value: "good", label: "Tốt", score: 0.9, displayLabel: "Tốt — 0,90" },
  { value: "completed", label: "Hoàn thành", score: 0.8, displayLabel: "Hoàn thành — 0,80" },
  { value: "not_met_1", label: "Chưa đạt lần 1", score: 0.75, displayLabel: "Chưa đạt lần 1 — 0,75" },
  { value: "not_met_2", label: "Chưa đạt lần 2", score: 0.5, displayLabel: "Chưa đạt lần 2 — 0,50" },
  { value: "not_met_3", label: "Chưa đạt lần 3", score: 0.25, displayLabel: "Chưa đạt lần 3 — 0,25" },
  { value: "not_met_4_or_incomplete", label: "Chưa đạt lần 4 / Chưa hoàn thành", score: 0.0, displayLabel: "Chưa đạt lần 4 / Chưa hoàn thành — 0,00" },
];

export const PROGRESS_OPTIONS: ProgressOption[] = [
  { value: "excellent", label: "Xuất sắc", score: 1.0, displayLabel: "Xuất sắc — 1,00" },
  { value: "good", label: "Tốt", score: 0.9, displayLabel: "Tốt — 0,90" },
  { value: "late_1", label: "Chậm lần 1", score: 0.75, displayLabel: "Chậm lần 1 — 0,75" },
  { value: "late_2", label: "Chậm lần 2", score: 0.5, displayLabel: "Chậm lần 2 — 0,50" },
  { value: "late_3", label: "Chậm lần 3", score: 0.25, displayLabel: "Chậm lần 3 — 0,25" },
  { value: "late_4_or_incomplete", label: "Chậm lần 4 / Chưa hoàn thành", score: 0.0, displayLabel: "Chậm lần 4 / Chưa hoàn thành — 0,00" },
];
