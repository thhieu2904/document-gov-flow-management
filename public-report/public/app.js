/**
 * Hệ thống Báo cáo Tiến độ Chỉ tiêu Nghị quyết
 * Frontend Application Script - Zalo & Mobile Touch Optimized
 */

const statusOrder = ["exceeded", "above_98", "above_68", "above_50", "below_50", "not_entered"];

const statusNames = {
  all: "Tất cả",
  exceeded: "Đạt và vượt",
  above_98: "Đạt trên 98%",
  above_68: "Đạt trên 68%",
  above_50: "Đạt trên 50%",
  below_50: "Đạt dưới 50%",
  not_entered: "Chưa đánh giá",
};

const $ = (id) => document.getElementById(id);

let report = null;
let selectedPeriod = null;
let selectedStatus = "all";
let searchTerm = "";

// Element builder helper
function element(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value != null) node.textContent = value;
  return node;
}

// Number & Percent formatting (Vietnamese standard)
function number(value) {
  return new Intl.NumberFormat("vi-VN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value);
}

function percent(value) {
  return value == null ? "Chưa nhập" : `${number(value)}%`;
}

function gapText(value) {
  if (value == null) return "Chưa đánh giá";
  if (value === 100) return "Đạt chuẩn 100%";
  if (value > 100) {
    return `Vượt ${number(value - 100)} điểm`;
  }
  return `Thiếu ${number(100 - value)} điểm`;
}

function timeText(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Chưa có bản lưu";
  const timeStr = new Intl.DateTimeFormat("vi-VN", {
    timeZone: "Asia/Ho_Chi_Minh",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
  const dateStr = new Intl.DateTimeFormat("vi-VN", {
    timeZone: "Asia/Ho_Chi_Minh",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(date);
  return `${timeStr} - ${dateStr}`;
}

function periodKey(period) {
  return `${period.year}-${period.month}`;
}

function normalize(value) {
  return String(value || "")
    .toLocaleLowerCase("vi-VN")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d");
}

function notice(message, isError = false) {
  const node = $("notice");
  node.textContent = message;
  node.classList.toggle("error", isError);
  node.hidden = !message;
}

function showGate(message = "") {
  $("dashboard").hidden = true;
  $("gate").hidden = false;
  $("gate-message").textContent = message;
}

function orderedRows(rows) {
  return [...rows].sort((a, b) => {
    const rank = statusOrder.indexOf(a.status) - statusOrder.indexOf(b.status);
    if (rank !== 0) return rank;
    if (a.percentage == null && b.percentage == null) return a.number - b.number;
    if (a.percentage == null) return 1;
    if (b.percentage == null) return -1;
    return b.percentage - a.percentage;
  });
}

// Summary highlights, distribution bar, and status filter chips
function drawSummary(period) {
  const highlights = $("summary-highlights");
  highlights.replaceChildren();

  const total = period.summary.total || 0;
  const exceededCount = period.summary.exceeded || 0;
  const exceededPercent = total > 0 ? ((exceededCount / total) * 100).toFixed(1).replace(".", ",") : "0";
  const notEnteredCount = period.summary.not_entered || 0;

  const cardsData = [
    {
      label: "Tổng số chỉ tiêu",
      value: String(total),
      subtext: "Theo dõi toàn diện",
      tone: "",
      icon: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/></svg>',
    },
    {
      label: "Đạt và vượt mốc 100%",
      value: String(exceededCount),
      subtext: `${exceededPercent}% tổng số chỉ tiêu`,
      tone: "success",
      icon: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
    },
    {
      label: "Chưa đánh giá / Chưa nhập",
      value: String(notEnteredCount),
      subtext: "Chờ số liệu tổng hợp",
      tone: notEnteredCount > 0 ? "warning" : "",
      icon: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
    },
  ];

  for (const item of cardsData) {
    const card = element("div", `highlight-card ${item.tone}`);

    const top = element("div", "highlight-top");
    top.append(element("span", "highlight-label", item.label));
    const iconSpan = element("span", "highlight-icon");
    iconSpan.innerHTML = item.icon;
    top.append(iconSpan);

    const valRow = element("div", "highlight-value-row");
    valRow.append(element("strong", "highlight-number", item.value));
    if (item.subtext) {
      valRow.append(element("span", "highlight-subtext", item.subtext));
    }

    card.append(top, valRow);
    highlights.append(card);
  }

  // Visual Distribution Bar
  const distBar = $("distribution-bar");
  distBar.replaceChildren();
  const distSummary = $("distribution-summary");
  distSummary.textContent = `${exceededCount}/${total} chỉ tiêu đạt/vượt 100%`;

  for (const status of statusOrder) {
    const count = period.summary[status] || 0;
    if (count > 0 && total > 0) {
      const segWidth = (count / total) * 100;
      const seg = element("div", `distribution-segment ${status}`);
      seg.style.width = `${segWidth}%`;
      seg.title = `${statusNames[status]}: ${count}/${total} (${segWidth.toFixed(1)}%)`;
      distBar.append(seg);
    }
  }

  // Filter Chips with touch horizontal scrolling
  const filters = $("summary");
  filters.replaceChildren();

  for (const status of ["all", ...statusOrder]) {
    const count = status === "all" ? period.summary.total : period.summary[status];
    const button = element("button", `status-filter${selectedStatus === status ? " active" : ""}`);
    button.type = "button";
    button.setAttribute("aria-pressed", String(selectedStatus === status));

    // Colored indicator dot
    const dot = element("span", `status-filter-dot ${status}`);
    const name = element("span", "status-filter-name", statusNames[status]);
    const badge = element("span", "status-filter-count", String(count));

    button.append(dot, name, badge);

    button.addEventListener("click", () => {
      selectedStatus = status;
      drawSummary(period);
      drawRows(period);
    });

    filters.append(button);
  }
}

function visibleRows(period) {
  const term = normalize(searchTerm.trim());
  return orderedRows(period.rows).filter((row) => {
    if (selectedStatus !== "all" && row.status !== selectedStatus) return false;
    if (!term) return true;
    return normalize(`${row.number} ${row.name} ${row.description || ""}`).includes(term);
  });
}

// Draw comparison chart and indicator detail cards
function drawRows(period) {
  const chart = $("chart");
  const details = $("details");
  chart.replaceChildren();
  details.replaceChildren();

  const rows = visibleRows(period);
  $("chart-count").textContent = `${rows.length} chỉ tiêu`;
  $("details-count").textContent = `${rows.length} / ${period.rows.length} chỉ tiêu`;

  if (!rows.length) {
    chart.append(element("p", "empty-state", "Không có chỉ tiêu nào phù hợp với bộ lọc hiện tại."));
    details.append(element("p", "empty-state", "Không tìm thấy chỉ tiêu nào phù hợp với từ khóa tìm kiếm."));
    return;
  }

  const maxValue = Math.max(110, ...period.rows.map((row) => row.percentage || 0)) + 8;
  const targetPosition = `${(100 / maxValue) * 100}%`;

  for (const row of rows) {
    // 1. Chart row
    const item = element("button", "chart-row");
    item.type = "button";
    item.title = `Chạm để xem chi tiết chỉ tiêu ${row.number}: ${row.name}`;

    const top = element("div", "chart-top");
    const nameWrap = element("div", "chart-name-wrap");
    nameWrap.append(
      element("span", "chart-num", `${String(row.number).padStart(2, "0")}.`),
      element("span", "chart-name", row.name)
    );
    top.append(nameWrap, element("strong", `chart-value ${row.status}`, percent(row.percentage)));

    const track = element("div", "chart-track");
    track.style.setProperty("--target-position", targetPosition);

    const bar = element("div", `chart-bar ${row.status}`);
    const barWidth = row.percentage == null ? 0 : Math.max(0, Math.min(100, (row.percentage / maxValue) * 100));
    bar.style.width = `${barWidth}%`;

    const targetLine = element("span", "chart-target-line");
    track.append(bar, targetLine);

    const meta = element("div", "chart-meta");
    meta.append(
      element("span", "", statusNames[row.status]),
      element("span", "chart-meta-gap", gapText(row.percentage))
    );

    item.append(top, track, meta);

    // Click on chart row smoothly scrolls to detail card & highlights it
    item.addEventListener("click", () => {
      const targetCard = $(`indicator-${row.number}`);
      if (targetCard) {
        targetCard.scrollIntoView({ behavior: "smooth", block: "center" });
        targetCard.classList.remove("highlight-flash");
        void targetCard.offsetWidth; // trigger reflow
        targetCard.classList.add("highlight-flash");
      }
    });

    chart.append(item);

    // 2. Detail Card
    const card = element("article", "detail-card");
    card.id = `indicator-${row.number}`;

    const head = element("div", "detail-head");
    const titleGroup = element("div", "detail-title-group");
    titleGroup.append(
      element("span", "detail-number-badge", `CHỈ TIÊU ${String(row.number).padStart(2, "0")}`),
      element("h3", "", row.name)
    );

    const resultBox = element("div", "detail-result-box");
    resultBox.append(
      element("strong", `detail-result-val ${row.status}`, percent(row.percentage))
    );

    head.append(titleGroup, resultBox);

    const badgesRow = element("div", "detail-badges-row");
    badgesRow.append(
      element("span", `status-badge ${row.status}`, statusNames[row.status]),
      element("span", "gap-badge", gapText(row.percentage))
    );

    // Description
    const descBox = element("div", "detail-desc-box");
    descBox.append(
      element("span", "detail-desc-label", "Mục tiêu, nhiệm vụ:"),
      element("p", "detail-desc-text", row.description || "Chưa có mô tả chỉ tiêu.")
    );

    card.append(head, badgesRow, descBox);

    // Evaluation Note (if present)
    if (row.note && row.note.trim()) {
      const noteBox = element("div", "detail-note-box");
      const noteLabel = element("span", "detail-note-label");
      noteLabel.innerHTML = `
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
          <path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/>
        </svg>
        Ghi chú đánh giá tiến độ:
      `;
      const noteText = element("p", "detail-note-text", row.note);
      noteBox.append(noteLabel, noteText);
      card.append(noteBox);
    }

    details.append(card);
  }
}

// Update the Period Stepper, Dropdown fallback, and Bottom Sheet Modal
function updatePeriodControls(periods) {
  const pickerSelect = $("period-select");
  pickerSelect.replaceChildren();

  const prevBtn = $("prev-period-btn");
  const nextBtn = $("next-period-btn");
  const modalList = $("period-modal-list");
  modalList.replaceChildren();

  if (!periods.length) {
    pickerSelect.append(new Option("Chưa có kỳ báo cáo", ""));
    $("current-period-name").textContent = "Chưa có dữ liệu";
    $("period-latest-badge").hidden = true;
    prevBtn.disabled = true;
    nextBtn.disabled = true;
    return;
  }

  // Populate standard select
  for (const period of periods) {
    pickerSelect.append(new Option(period.name, periodKey(period)));
  }

  // Current period index in periods array (periods[0] is newest)
  const currentIndex = periods.findIndex((p) => periodKey(p) === selectedPeriod);
  const safeIndex = currentIndex === -1 ? 0 : currentIndex;
  const currentPeriodObj = periods[safeIndex];

  selectedPeriod = periodKey(currentPeriodObj);
  pickerSelect.value = selectedPeriod;

  // Update Stepper Display
  $("current-period-name").textContent = currentPeriodObj.name;
  $("period-latest-badge").hidden = safeIndex !== 0;

  // Stepper arrows:
  // Next button (newer period -> towards index 0)
  // Prev button (older period -> towards index periods.length - 1)
  nextBtn.disabled = safeIndex <= 0;
  prevBtn.disabled = safeIndex >= periods.length - 1;

  // Populate Bottom Sheet Modal List
  periods.forEach((period, idx) => {
    const itemBtn = element("button", `period-choice-item${periodKey(period) === selectedPeriod ? " active" : ""}`);
    itemBtn.type = "button";

    const left = element("div", "choice-left");
    const titleRow = element("div", "choice-title-row");
    titleRow.append(element("span", "choice-name", period.name));

    if (idx === 0) {
      const latestTag = element("span", "badge-latest", "Kỳ mới nhất");
      titleRow.append(latestTag);
    }

    const sub = element(
      "span",
      "choice-sub",
      `${period.summary.total} chỉ tiêu · ${period.summary.exceeded} đạt/vượt 100%`
    );
    left.append(titleRow, sub);

    const right = element("div", "choice-status-indicator");
    if (periodKey(period) === selectedPeriod) {
      right.innerHTML = `
        <span class="choice-active-tag">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3">
            <polyline points="20 6 9 17 4 12"/>
          </svg>
          Đang xem
        </span>
      `;
    }

    itemBtn.append(left, right);

    itemBtn.addEventListener("click", () => {
      changePeriod(periodKey(period));
      closePeriodModal();
    });

    modalList.append(itemBtn);
  });
}

function changePeriod(newPeriodKey) {
  selectedPeriod = newPeriodKey;
  selectedStatus = "all";
  searchTerm = "";
  $("search-input").value = "";
  $("clear-search-btn").hidden = true;
  notice("");
  render();
}

// Modal open/close handling
function openPeriodModal() {
  $("period-modal").hidden = false;
  $("period-picker-trigger").setAttribute("aria-expanded", "true");
  document.body.style.overflow = "hidden"; // Prevent body scroll behind modal
}

function closePeriodModal() {
  $("period-modal").hidden = true;
  $("period-picker-trigger").setAttribute("aria-expanded", "false");
  document.body.style.overflow = "";
}

// Main Render Function
function render() {
  $("gate").hidden = true;
  $("dashboard").hidden = false;
  $("demo-banner").hidden = !report?.demo;
  $("updated-at").textContent = report ? timeText(report.generated_at) : "Chưa có bản lưu";

  const periods = report?.periods || [];

  if (!periods.length) {
    updatePeriodControls([]);
    $("summary-highlights").replaceChildren();
    $("summary").replaceChildren();
    $("distribution-bar").replaceChildren();
    $("distribution-summary").textContent = "";
    $("chart").replaceChildren(element("p", "empty-state", "Chưa có dữ liệu báo cáo."));
    $("details").replaceChildren();
    $("period-caption").textContent = "";
    $("chart-count").textContent = "";
    $("details-count").textContent = "";
    return;
  }

  // Default to first period (newest) if not set or invalid
  if (!periods.some((p) => periodKey(p) === selectedPeriod)) {
    selectedPeriod = periodKey(periods[0]);
  }

  updatePeriodControls(periods);

  const activePeriod = periods.find((item) => periodKey(item) === selectedPeriod) || periods[0];
  $("period-caption").textContent = activePeriod.name;

  drawSummary(activePeriod);
  drawRows(activePeriod);
}

async function readResponse(response) {
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw Object.assign(new Error(body.error || "Không tải được báo cáo."), {
      status: response.status,
    });
  }
  return body;
}

async function loadSavedReport() {
  try {
    report = await readResponse(await fetch("/api/report", { cache: "no-store" }));
    render();
  } catch (error) {
    if (error.status === 401) {
      return showGate();
    }
    report = null;
    render();
    notice(error.message, true);
  }
}

// ==========================================================================
// Event Listeners
// ==========================================================================

// Unlock Form
$("unlock-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = $("unlock-form").querySelector('button[type="submit"]');
  button.disabled = true;
  $("gate-message").textContent = "";

  try {
    await readResponse(
      await fetch("/api/unlock", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password: $("password").value }),
      })
    );
    $("password").value = "";
    await loadSavedReport();
  } catch (error) {
    $("gate-message").textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

// Toggle password visibility
$("toggle-password-btn").addEventListener("click", () => {
  const passInput = $("password");
  const isPass = passInput.type === "password";
  passInput.type = isPass ? "text" : "password";

  const eyeIcon = $("eye-icon");
  if (isPass) {
    eyeIcon.innerHTML = `
      <path d="M9.88 9.88a3 3 0 1 0 4.24 4.24"/>
      <path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68"/>
      <path d="M6.61 6.61A13.526 13.526 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61"/>
      <line x1="2" y1="2" x2="22" y2="22"/>
    `;
  } else {
    eyeIcon.innerHTML = `
      <path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/>
      <circle cx="12" cy="12" r="3"/>
    `;
  }
});

// Period Stepper & Modal Triggers
$("period-picker-trigger").addEventListener("click", openPeriodModal);
$("period-modal-close").addEventListener("click", closePeriodModal);

$("period-modal").addEventListener("click", (event) => {
  if (event.target === $("period-modal")) {
    closePeriodModal();
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !$("period-modal").hidden) {
    closePeriodModal();
  }
});

// Stepper Prev (Older)
$("prev-period-btn").addEventListener("click", () => {
  const periods = report?.periods || [];
  const currentIndex = periods.findIndex((p) => periodKey(p) === selectedPeriod);
  if (currentIndex < periods.length - 1) {
    changePeriod(periodKey(periods[currentIndex + 1]));
  }
});

// Stepper Next (Newer)
$("next-period-btn").addEventListener("click", () => {
  const periods = report?.periods || [];
  const currentIndex = periods.findIndex((p) => periodKey(p) === selectedPeriod);
  if (currentIndex > 0) {
    changePeriod(periodKey(periods[currentIndex - 1]));
  }
});

// Fallback native select listener (for automated tests or accessibility tools)
$("period-select").addEventListener("change", (event) => {
  changePeriod(event.target.value);
});

// Search input
$("search-input").addEventListener("input", (event) => {
  searchTerm = event.target.value;
  $("clear-search-btn").hidden = !searchTerm;
  const period = report?.periods.find((item) => periodKey(item) === selectedPeriod);
  if (period) drawRows(period);
});

$("clear-search-btn").addEventListener("click", () => {
  $("search-input").value = "";
  searchTerm = "";
  $("clear-search-btn").hidden = true;
  const period = report?.periods.find((item) => periodKey(item) === selectedPeriod);
  if (period) drawRows(period);
  $("search-input").focus();
});

// Refresh button
$("refresh-button").addEventListener("click", async () => {
  const button = $("refresh-button");
  const icon = button.querySelector(".btn-icon");
  const textNode = $("refresh-button-text");

  button.disabled = true;
  if (icon) icon.classList.add("spin-icon");
  if (textNode) textNode.textContent = "Đang cập nhật…";
  notice("");

  try {
    const result = await readResponse(await fetch("/api/refresh", { method: "POST" }));
    report = result.report;
    render();
    notice("Đã cập nhật số liệu mới nhất từ máy chủ thành công.");
  } catch (error) {
    if (error.status === 401) {
      return showGate("Phiên xem đã hết hạn. Vui lòng nhập lại mật khẩu.");
    }
    // Friendly error keeping existing report
    const lastSaved = report ? timeText(report.generated_at) : "";
    const detailMsg = error.message || "Máy chủ nội bộ hiện đang tắt hoặc không phản hồi.";
    notice(
      `${detailMsg} Hệ thống vẫn giữ nguyên bản lưu gần nhất ${lastSaved ? `(lúc ${lastSaved})` : ""}.`,
      true
    );
  } finally {
    button.disabled = false;
    if (icon) icon.classList.remove("spin-icon");
    if (textNode) textNode.textContent = "Cập nhật ngay";
  }
});

// Dismiss demo banner button
$("dismiss-demo-btn")?.addEventListener("click", () => {
  $("demo-banner").hidden = true;
});

// Logout button
$("logout-button").addEventListener("click", async () => {
  await fetch("/api/logout", { method: "POST" }).catch(() => {});
  report = null;
  showGate();
});

// Initial boot
loadSavedReport();
