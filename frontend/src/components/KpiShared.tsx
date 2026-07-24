import clsx from "clsx";
import { ChevronLeft, ChevronRight, Calendar } from "lucide-react";
import { api } from "../api";
import { labels } from "../labels";
import type { KpiPeriod, KpiStatus } from "../types";

export const KPI_STATUS_ORDER: KpiStatus[] = ["exceeded", "above_98", "above_68", "above_50", "below_50", "not_entered"];

export const KPI_STATUS_COLORS: Record<KpiStatus, string> = {
  exceeded: "#15803d",
  above_98: "#65a30d",
  above_68: "#d97706",
  above_50: "#ea580c",
  below_50: "#dc2626",
  not_entered: "#94a3b8",
};

const statusTone: Record<KpiStatus, string> = {
  exceeded: "bg-emerald-50 text-emerald-800 border-emerald-200",
  above_98: "bg-lime-50 text-lime-800 border-lime-200",
  above_68: "bg-amber-50 text-amber-800 border-amber-200",
  above_50: "bg-orange-50 text-orange-800 border-orange-200",
  below_50: "bg-red-50 text-red-800 border-red-200",
  not_entered: "bg-slate-100 text-slate-600 border-slate-200",
};

export function classifyKpiStatus(percentage: number | null): KpiStatus {
  if (percentage === null || Number.isNaN(percentage)) return "not_entered";
  if (percentage >= 100) return "exceeded";
  if (percentage >= 98) return "above_98";
  if (percentage >= 68) return "above_68";
  if (percentage >= 50) return "above_50";
  return "below_50";
}

export function KpiStatusBadge({ status }: { status: KpiStatus }) {
  return <span className={clsx("inline-flex rounded-full border px-2.5 py-1 text-xs font-bold", statusTone[status])}>{labels.kpiStatus[status]}</span>;
}

export function kpiRowTone(status: KpiStatus) {
  return {
    exceeded: "bg-emerald-50/40 hover:bg-emerald-50",
    above_98: "bg-lime-50/40 hover:bg-lime-50",
    above_68: "bg-amber-50/40 hover:bg-amber-50",
    above_50: "bg-orange-50/40 hover:bg-orange-50",
    below_50: "bg-red-50/40 hover:bg-red-50",
    not_entered: "bg-slate-50 hover:bg-slate-100",
  }[status];
}

export function formatKpiPercent(value: number | null) {
  if (value === null) return "Chưa nhập";
  return `${value.toLocaleString("vi-VN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}%`;
}

export async function loadKpiPeriods() {
  return api<KpiPeriod[]>("/kpi/periods");
}

export function currentKpiMonth() {
  const now = new Date();
  return { month: now.getMonth() + 1, year: now.getFullYear() };
}

/** Return the latest period that has data, or fall back to current month. */
export function latestKpiMonth(periods: KpiPeriod[]) {
  if (!periods.length) return currentKpiMonth();
  const sorted = [...periods].sort((a, b) => a.year === b.year ? b.month - a.month : b.year - a.year);
  return { month: sorted[0].month, year: sorted[0].year };
}

export function findKpiPeriod(periods: KpiPeriod[], month: number, year: number) {
  return periods.find((period) => period.month === month && period.year === year) || null;
}

export function kpiMonthName(month: number, year: number) {
  return `Tháng ${month}/${year}`;
}

export function kpiMonthOptions() {
  return Array.from({ length: 12 }, (_, index) => index + 1);
}

export function kpiYearOptions(periods: KpiPeriod[] = [], selectedYear?: number) {
  const current = currentKpiMonth().year;
  const years = new Set([current, ...periods.map((period) => period.year)]);
  if (selectedYear != null) years.add(selectedYear);
  return Array.from(years).sort((a, b) => b - a);
}

export function compactIndicatorName(name: string, max = 34) {
  const compact = name
    .replace(/^phấn đấu\s+/i, "")
    .replace(/^tỷ lệ\s+/i, "")
    .replace(/^tổng\s+/i, "")
    .replace(/\s+/g, " ")
    .trim();
  return compact.length > max ? `${compact.slice(0, max - 3).trim()}...` : compact;
}

export function targetGapText(value: number | null) {
  if (value === null) return "Chưa đánh giá";
  const gap = value - 100;
  if (gap >= 0) return `Vượt ${gap.toLocaleString("vi-VN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} điểm`;
  return `Thiếu ${Math.abs(gap).toLocaleString("vi-VN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} điểm`;
}

const MONTH_NAMES = ["", "Th1", "Th2", "Th3", "Th4", "Th5", "Th6", "Th7", "Th8", "Th9", "Th10", "Th11", "Th12"];
const MONTH_FULL_NAMES = ["", "Tháng 1", "Tháng 2", "Tháng 3", "Tháng 4", "Tháng 5", "Tháng 6", "Tháng 7", "Tháng 8", "Tháng 9", "Tháng 10", "Tháng 11", "Tháng 12"];

function stepMonth(month: number, year: number, delta: -1 | 1): { month: number; year: number } {
  let m = month + delta;
  let y = year;
  if (m < 1) { m = 12; y -= 1; }
  if (m > 12) { m = 1; y += 1; }
  return { month: m, year: y };
}

export function MonthPicker({
  periods,
  month,
  year,
  onMonthChange,
  onYearChange,
}: {
  periods: KpiPeriod[];
  month: number;
  year: number;
  onMonthChange: (value: number) => void;
  onYearChange: (value: number) => void;
}) {
  const hasData = (m: number, y: number) => periods.some((p) => p.month === m && p.year === y);
  const currentPeriod = findKpiPeriod(periods, month, year);

  function go(delta: -1 | 1) {
    const next = stepMonth(month, year, delta);
    onMonthChange(next.month);
    onYearChange(next.year);
  }

  return (
    <div className="flex items-center gap-0">
      {/* Prev button */}
      <button
        type="button"
        onClick={() => go(-1)}
        className="flex h-10 w-10 items-center justify-center rounded-l-lg border border-slate-200 bg-white text-slate-600 transition-all hover:bg-slate-50 hover:text-[#214b74] active:scale-95"
        title="Tháng trước"
      >
        <ChevronLeft size={18} strokeWidth={2.5} />
      </button>

      {/* Center: year selector + month strip */}
      <div className="flex flex-col items-center border-y border-slate-200 bg-white px-1 py-1.5">
        {/* Year selector */}
        <div className="flex items-center gap-1.5 px-2">
          <Calendar size={13} className="text-slate-400" />
          <select
            className="cursor-pointer appearance-none border-none bg-transparent py-0 pr-4 pl-0.5 text-xs font-extrabold text-[#214b74] outline-none"
            value={year}
            onChange={(e) => onYearChange(Number(e.target.value))}
          >
            {kpiYearOptions(periods, year).map((y) => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>
        </div>

        {/* Month strip */}
        <div className="mt-1 flex gap-0.5">
          {kpiMonthOptions().map((m) => {
            const isActive = m === month;
            const periodHasData = hasData(m, year);
            return (
              <button
                key={m}
                type="button"
                onClick={() => onMonthChange(m)}
                title={`${MONTH_FULL_NAMES[m]} ${year}${periodHasData ? " · Có dữ liệu" : ""}`}
                className={clsx(
                  "relative flex flex-col items-center rounded-md px-2 py-1 text-[11px] font-bold transition-all",
                  isActive
                    ? "bg-[#214b74] text-white shadow-sm"
                    : periodHasData
                      ? "text-[#214b74] hover:bg-blue-50"
                      : "text-slate-400 hover:bg-slate-50 hover:text-slate-600",
                )}
              >
                {MONTH_NAMES[m]}
                {periodHasData && (
                  <span className={clsx(
                    "mt-0.5 h-1 w-1 rounded-full",
                    isActive ? "bg-emerald-300" : "bg-emerald-500",
                  )} />
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Next button */}
      <button
        type="button"
        onClick={() => go(1)}
        className="flex h-10 w-10 items-center justify-center rounded-r-lg border border-slate-200 bg-white text-slate-600 transition-all hover:bg-slate-50 hover:text-[#214b74] active:scale-95"
        title="Tháng sau"
      >
        <ChevronRight size={18} strokeWidth={2.5} />
      </button>

      {/* Status label */}
      <div className="ml-3 text-sm font-bold">
        <p className="text-[#214b74]">{MONTH_FULL_NAMES[month]} {year}</p>
        <p className={currentPeriod ? "text-emerald-600" : "text-slate-400"}>
          {currentPeriod ? `${currentPeriod.entered_count}/${currentPeriod.total_count} đã nhập` : "Chưa có dữ liệu"}
        </p>
      </div>
    </div>
  );
}

export function PeriodSelect({ periods, value, onChange }: { periods: KpiPeriod[]; value: string; onChange: (value: string) => void }) {
  return (
    <select className="field min-w-[220px]" value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">Chọn kỳ báo cáo</option>
      {periods.map((period) => <option key={period.id} value={period.id}>{period.name} · {period.status === "open" ? "Đang mở" : "Đã đóng"}</option>)}
    </select>
  );
}
