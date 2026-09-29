const REPORT_KEY = "report:all";
const SESSION_SECONDS = 30 * 24 * 60 * 60;
const MAX_REPORT_BYTES = 10 * 1024 * 1024;
const ENCODER = new TextEncoder();
const STATUSES = ["exceeded", "above_98", "above_68", "above_50", "below_50", "not_entered"];

function json(data, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "private, no-store",
      "X-Content-Type-Options": "nosniff",
      "X-Robots-Tag": "noindex, nofollow",
      ...extraHeaders,
    },
  });
}

async function sameSecret(left, right) {
  const [aHash, bHash] = await Promise.all([
    crypto.subtle.digest("SHA-256", ENCODER.encode(left)),
    crypto.subtle.digest("SHA-256", ENCODER.encode(right)),
  ]);
  const a = new Uint8Array(aHash);
  const b = new Uint8Array(bHash);
  let difference = 0;
  for (let i = 0; i < a.length; i += 1) difference |= a[i] ^ b[i];
  return difference === 0;
}

function toHex(buffer) {
  return Array.from(new Uint8Array(buffer), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

async function signSession(expires, env) {
  // A change to the view password invalidates all existing viewer cookies.
  const key = await crypto.subtle.importKey(
    "raw",
    ENCODER.encode(`${env.SESSION_SECRET}:${env.VIEW_PASSWORD}`),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  return toHex(await crypto.subtle.sign("HMAC", key, ENCODER.encode(`report:${expires}`)));
}

async function isUnlocked(request, env) {
  const match = (request.headers.get("Cookie") || "").match(/(?:^|;\s*)report_session=([0-9]+)\.([a-f0-9]{64})(?:;|$)/);
  if (!match) return false;
  const expires = Number(match[1]);
  if (!Number.isSafeInteger(expires) || expires <= Math.floor(Date.now() / 1000)) return false;
  return sameSecret(match[2], await signSession(expires, env));
}

function validSnapshot(snapshot) {
  if (!snapshot || snapshot.version !== 1 || Number.isNaN(Date.parse(snapshot.generated_at))) return false;
  if (!Array.isArray(snapshot.periods) || snapshot.periods.length > 240) return false;
  const periodKeys = new Set();
  for (const period of snapshot.periods) {
    if (!period || !Number.isInteger(period.month) || period.month < 1 || period.month > 12) return false;
    if (!Number.isInteger(period.year) || period.year < 2020 || period.year > 2100) return false;
    const periodKey = `${period.year}-${period.month}`;
    if (periodKeys.has(periodKey)) return false;
    periodKeys.add(periodKey);
    if (typeof period.name !== "string" || period.name.length > 100 || !Array.isArray(period.rows) || period.rows.length > 100) return false;
    if (!period.summary || period.summary.total !== period.rows.length) return false;
    const counts = Object.fromEntries(STATUSES.map((status) => [status, 0]));
    const numbers = new Set();
    for (const row of period.rows) {
      if (!row || !Number.isInteger(row.number) || row.number < 1 || numbers.has(row.number)) return false;
      numbers.add(row.number);
      if (typeof row.name !== "string" || !row.name.trim() || row.name.length > 500) return false;
      if (row.description != null && (typeof row.description !== "string" || row.description.length > 10000)) return false;
      if (row.note != null && (typeof row.note !== "string" || row.note.length > 20000)) return false;
      if (row.percentage != null && (typeof row.percentage !== "number" || !Number.isFinite(row.percentage) || row.percentage < 0)) return false;
      if (!STATUSES.includes(row.status)) return false;
      counts[row.status] += 1;
    }
    for (const status of STATUSES) if (period.summary[status] !== counts[status]) return false;
  }
  return true;
}

async function syncFromOrigin(env) {
  if (!env.SOURCE_URL?.startsWith("https://") || !env.SOURCE_TOKEN) throw new Error("Source is not configured");
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 12000);
  let response;
  try {
    response = await fetch(env.SOURCE_URL, {
      headers: { Authorization: `Bearer ${env.SOURCE_TOKEN}`, "Cache-Control": "no-cache" },
      signal: controller.signal,
    });
  } finally {
    clearTimeout(timeout);
  }
  if (!response.ok) throw new Error(`Source returned ${response.status}`);
  if (Number(response.headers.get("Content-Length") || 0) > MAX_REPORT_BYTES) throw new Error("Snapshot is too large");
  const raw = await response.text();
  if (ENCODER.encode(raw).byteLength > MAX_REPORT_BYTES) throw new Error("Snapshot is too large");
  let snapshot;
  try { snapshot = JSON.parse(raw); } catch { throw new Error("Source returned invalid JSON"); }
  if (!validSnapshot(snapshot)) throw new Error("Source returned an invalid snapshot");
  await env.REPORT_KV.put(REPORT_KEY, raw);
  return snapshot;
}

export default {
  async fetch(request, env) {
    const path = new URL(request.url).pathname;
    if (!env.REPORT_KV || !env.VIEW_PASSWORD || !env.SESSION_SECRET || !env.SOURCE_TOKEN || !env.LOGIN_LIMITER || !env.REFRESH_LIMITER) {
      return json({ error: "Trang báo cáo chưa được cấu hình đầy đủ." }, 503);
    }

    if (path === "/api/unlock" && request.method === "POST") {
      const ip = request.headers.get("CF-Connecting-IP") || "unknown";
      const allowed = await env.LOGIN_LIMITER.limit({ key: ip });
      if (!allowed.success) return json({ error: "Bạn đã thử quá nhiều lần. Vui lòng đợi một phút." }, 429);
      let body;
      try { body = await request.json(); } catch { return json({ error: "Yêu cầu không hợp lệ." }, 400); }
      if (typeof body?.password !== "string" || body.password.length < 1 || body.password.length > 256) return json({ error: "Mật khẩu không hợp lệ." }, 400);
      if (!await sameSecret(body.password, env.VIEW_PASSWORD)) return json({ error: "Mật khẩu chưa đúng." }, 401);
      const expires = Math.floor(Date.now() / 1000) + SESSION_SECONDS;
      const signature = await signSession(expires, env);
      return json({ ok: true }, 200, {
        "Set-Cookie": `report_session=${expires}.${signature}; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=${SESSION_SECONDS}`,
      });
    }

    if (path === "/api/logout" && request.method === "POST") {
      return json({ ok: true }, 200, {
        "Set-Cookie": "report_session=; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=0",
      });
    }

    if (path === "/api/report" && request.method === "GET") {
      if (!await isUnlocked(request, env)) return json({ error: "Cần nhập mật khẩu." }, 401);
      const stored = await env.REPORT_KV.get(REPORT_KEY);
      if (!stored) return json({ error: "Chưa có báo cáo được đồng bộ." }, 404);
      return new Response(stored, {
        headers: {
          "Content-Type": "application/json; charset=utf-8",
          "Cache-Control": "private, no-store",
          "X-Content-Type-Options": "nosniff",
          "X-Robots-Tag": "noindex, nofollow",
        },
      });
    }

    if (path === "/api/refresh" && request.method === "POST") {
      if (!await isUnlocked(request, env)) return json({ error: "Cần nhập mật khẩu." }, 401);
      const allowed = await env.REFRESH_LIMITER.limit({ key: "all-viewers" });
      if (!allowed.success) return json({ error: "Vừa có yêu cầu cập nhật. Vui lòng thử lại sau một phút." }, 429);
      try {
        const report = await syncFromOrigin(env);
        // Return the new snapshot directly: KV may take a little time to show it in another region.
        return json({ updated: true, report });
      } catch (error) {
        console.info("Manual report refresh retained the saved snapshot:", error.message);
        return json({ updated: false, error: "Không liên lạc được server nội bộ. Bạn vẫn xem được bản lưu gần nhất." }, 503);
      }
    }

    return json({ error: "Không tìm thấy." }, 404);
  },

  async scheduled(_controller, env) {
    try {
      await syncFromOrigin(env);
    } catch (error) {
      // The office server is expected to be off overnight; leave the last snapshot intact.
      console.info("Hourly report sync retained the saved snapshot:", error.message);
    }
  },
};
