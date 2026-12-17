import assert from "node:assert/strict";
import test from "node:test";
import { options } from "../scripts/verify-local-installation.mjs";

test("live mutation requires explicit simulation, identity and run-specific local report", () => {
  assert.throws(() => options([]), /allow-synthetic/);
  assert.throws(() => options(["--allow-synthetic"]), /username/);
  assert.throws(() => options(["--allow-synthetic", "--username", "admin"]), /report path/);
  const required = ["--allow-synthetic", "--username", "admin", "--out"];
  assert.throws(() => options([...required, "../outside.json"]), /under reports/);
  assert.throws(() => options([...required, "reports/../outside.json"]), /under reports/);
  assert.throws(() => options([...required, "reports/test.json", "--url", "https://outside.test"]), /option/);
  assert.throws(() => options(["--allow-synthetic", "--username", "https://outside.test", "--out", "reports/test.json"]), /username/);
  const result = options([...required, "reports/runs/local/test.json"]);
  assert.equal(result.username, "admin");
  assert(result.out.endsWith("test.json"));
});
