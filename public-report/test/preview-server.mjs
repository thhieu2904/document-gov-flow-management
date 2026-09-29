// Local visual preview only. It serves repository demo data and never contacts the office server.
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const publicDir = join(here, "..", "public");
const files = new Map([
  ["/", ["index.html", "text/html; charset=utf-8"]],
  ["/styles.css", ["styles.css", "text/css; charset=utf-8"]],
  ["/app.js", ["app.js", "text/javascript; charset=utf-8"]],
  ["/LOGO_HCC.jpg", ["LOGO_HCC.jpg", "image/jpeg"]],
]);

createServer(async (request, response) => {
  const path = new URL(request.url, "http://127.0.0.1").pathname;
  try {
    if (path === "/api/report") {
      response.writeHead(200, { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" });
      response.end(await readFile(join(here, "preview-report.json")));
      return;
    }
    if (path === "/api/refresh") {
      response.writeHead(503, { "Content-Type": "application/json; charset=utf-8" });
      response.end(JSON.stringify({ error: "Đây là bản xem thử. Chức năng cập nhật sẽ hoạt động sau khi kết nối server thật." }));
      return;
    }
    if (files.has(path)) {
      const [name, contentType] = files.get(path);
      response.writeHead(200, { "Content-Type": contentType, "Cache-Control": "no-store" });
      response.end(await readFile(join(publicDir, name)));
      return;
    }
    response.writeHead(404);
    response.end();
  } catch {
    response.writeHead(500);
    response.end();
  }
}).listen(8788, "127.0.0.1", () => console.log("Demo dashboard: http://127.0.0.1:8788"));
