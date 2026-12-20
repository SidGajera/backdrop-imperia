#!/usr/bin/env node
/**
 * Unit test for web error mapping and PII sanitization logic (zero external deps).
 */

import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, "..");

const errorMapSrc = fs.readFileSync(
  path.join(REPO_ROOT, "web", "src", "lib", "error-map.ts"),
  "utf8",
);
const monitoringSrc = fs.readFileSync(
  path.join(REPO_ROOT, "web", "src", "lib", "monitoring.ts"),
  "utf8",
);

// Verify required status codes and PII scrubbing rules exist.
for (const code of [
  "bad_request",
  "unauthorized",
  "forbidden",
  "not_found",
  "conflict",
  "gone",
  "validation_error",
  "rate_limited",
  "internal_error",
  "service_unavailable",
  "network_error",
]) {
  assert.ok(errorMapSrc.includes(code), `error-map.ts missing code: ${code}`);
}
assert.ok(
  /traceback|sqlalchemy/i.test(errorMapSrc),
  "error-map.ts must filter internal traceback/SQL strings",
);
assert.ok(
  monitoringSrc.includes("[REDACTED]") &&
    /email/i.test(monitoringSrc) &&
    /phone/i.test(monitoringSrc) &&
    /password/i.test(monitoringSrc),
  "monitoring.ts must redact PII fields",
);

// Runtime verification using Node 22+ TypeScript strip-types or dynamic import fallback.
const ts = await import("file:///" + path.join(REPO_ROOT, "web", "node_modules", "typescript", "lib", "typescript.js").replace(/\\/g, "/"));
const compile = (code) =>
  ts.default.transpileModule(code, {
    compilerOptions: { module: ts.default.ModuleKind.ESNext, target: ts.default.ScriptTarget.ES2022 },
  }).outputText;

const errorMapMod = await import(
  `data:text/javascript;base64,${Buffer.from(compile(errorMapSrc)).toString("base64")}`
);
const monitoringMod = await import(
  `data:text/javascript;base64,${Buffer.from(compile(monitoringSrc)).toString("base64")}`
);

const p422 = errorMapMod.parseProblemDetails(
  {
    type: "urn:backdrop:error:validation_error",
    title: "Validation Error",
    status: 422,
    detail: "Please check fields.",
    code: "validation_error",
    request_id: "req_abc12345",
    errors: [{ field: "body.phone", message: "Enter a valid phone number." }],
  },
  422,
  "req_abc12345",
);
assert.equal(p422.code, "validation_error");
assert.equal(p422.request_id, "req_abc12345");
assert.equal(p422.errors?.length, 1);

const p500 = errorMapMod.parseProblemDetails(
  {
    status: 500,
    code: "internal_error",
    detail: "Traceback: sqlalchemy SELECT * FROM users",
    request_id: "req_500xyz",
  },
  500,
  null,
);
assert.ok(!p500.detail.toLowerCase().includes("sqlalchemy"));
assert.ok(!p500.detail.toLowerCase().includes("traceback"));
assert.equal(p500.request_id, "req_500xyz");

const pNet = errorMapMod.parseProblemDetails(null, 0, null);
assert.equal(pNet.code, "network_error");
assert.ok(pNet.detail.toLowerCase().includes("offline"));

const scrubbed = monitoringMod.sanitizeContext({
  email: "x@y.com",
  phone: "+919999999999",
  nested: { csrfToken: "abc", orderNumber: "BI-1" },
});
assert.equal(scrubbed.email, "[REDACTED]");
assert.equal(scrubbed.phone, "[REDACTED]");
assert.equal(scrubbed.nested.csrfToken, "[REDACTED]");
assert.equal(scrubbed.nested.orderNumber, "BI-1");

console.log("OK: test_error_map passed (all RFC 9457 mappings and PII redaction checks green).");
