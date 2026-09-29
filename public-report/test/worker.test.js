import assert from "node:assert/strict";
import test from "node:test";
import worker from "../src/index.js";

function snapshot() {
  return {
    version: 1,
    generated_at: "2026-09-29T08:00:00+00:00",
    periods: [
      {
        month: 9, year: 2026, name: "Tháng 9/2026",
        summary: { total: 1, exceeded: 1, above_98: 0, above_68: 0, above_50: 0, below_50: 0, not_entered: 0 },
        rows: [{ number: 1, name: "Chỉ tiêu mẫu", description: "Mô tả", percentage: 101, status: "exceeded", note: "Đã hoàn thành" }],
      },
      {
        month: 8, year: 2026, name: "Tháng 8/2026",
        summary: { total: 1, exceeded: 0, above_98: 0, above_68: 1, above_50: 0, below_50: 0, not_entered: 0 },
        rows: [{ number: 1, name: "Chỉ tiêu mẫu", description: "Mô tả", percentage: 75, status: "above_68", note: null }],
      },
    ],
  };
}

function environment() {
  const data = new Map();
  return {
    REPORT_KV: {
      get: async (key) => data.get(key) ?? null,
      put: async (key, value) => { data.set(key, value); },
    },
    VIEW_PASSWORD: "viewer-secret",
    SESSION_SECRET: "session-secret-for-tests",
    SOURCE_TOKEN: "source-test-secret",
    SOURCE_URL: "https://example.test/api/kpi/public-report-snapshot",
    LOGIN_LIMITER: { limit: async () => ({ success: true }) },
    REFRESH_LIMITER: { limit: async () => ({ success: true }) },
  };
}

function request(path, options = {}) {
  return new Request(`https://report.example.test${path}`, options);
}

test("private snapshot remains available when the origin goes offline", async (t) => {
  const env = environment();
  const originalFetch = globalThis.fetch;
  t.after(() => { globalThis.fetch = originalFetch; });
  globalThis.fetch = async (_url, options) => {
    assert.equal(options.headers.Authorization, "Bearer source-test-secret");
    return new Response(JSON.stringify(snapshot()), { status: 200 });
  };

  assert.equal((await worker.fetch(request("/api/report"), env)).status, 401);
  assert.equal((await worker.fetch(request("/api/unlock", {
    method: "POST", body: JSON.stringify({ password: "wrong" }),
  }), env)).status, 401);
  const unlocked = await worker.fetch(request("/api/unlock", {
    method: "POST", body: JSON.stringify({ password: "viewer-secret" }),
  }), env);
  assert.equal(unlocked.status, 200);
  const cookie = unlocked.headers.get("set-cookie").split(";")[0];
  const headers = { Cookie: cookie };

  const refreshed = await worker.fetch(request("/api/refresh", { method: "POST", headers }), env);
  assert.equal(refreshed.status, 200);
  assert.equal((await refreshed.json()).report.periods.length, 2);
  assert.equal((await (await worker.fetch(request("/api/report", { headers }), env)).json()).periods.length, 2);

  globalThis.fetch = async () => { throw new Error("office server is off"); };
  assert.equal((await worker.fetch(request("/api/refresh", { method: "POST", headers }), env)).status, 503);
  assert.equal((await (await worker.fetch(request("/api/report", { headers }), env)).json()).periods.length, 2);
  assert.equal((await worker.fetch(request("/api/report", { headers }), { ...env, VIEW_PASSWORD: "changed" })).status, 401);
});

test("hourly sync rejects malformed source data and keeps the last good copy", async (t) => {
  const env = environment();
  await env.REPORT_KV.put("report:all", JSON.stringify(snapshot()));
  const originalFetch = globalThis.fetch;
  t.after(() => { globalThis.fetch = originalFetch; });
  globalThis.fetch = async () => new Response(JSON.stringify({ version: 1, periods: [{ rows: [] }] }), { status: 200 });
  await worker.scheduled({}, env);
  assert.deepEqual(JSON.parse(await env.REPORT_KV.get("report:all")), snapshot());
});
