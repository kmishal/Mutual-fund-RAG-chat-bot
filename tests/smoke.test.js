import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

test("phase 0 project scripts are configured", () => {
  const packageJson = JSON.parse(
    readFileSync(new URL("../package.json", import.meta.url), "utf8")
  );

  assert.equal(packageJson.scripts.dev, "next dev");
  assert.equal(packageJson.scripts.test, "python3 -m pytest");
  assert.equal(packageJson.scripts["test:node"], "node --test");
  assert.equal(packageJson.scripts["api:dev"], "uvicorn backend.api.app:app --reload");
  assert.equal(packageJson.private, true);
});
