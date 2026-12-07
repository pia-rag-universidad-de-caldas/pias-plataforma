import { test } from "node:test";
import assert from "node:assert/strict";
import { loadSettings, normalizeBase } from "../src/settings.js";

test("normalizeBase drops the trailing slashes", () => {
  assert.equal(normalizeBase(" http://h:8000// "), "http://h:8000");
});

test("loadSettings gives the config, cleaned", () => {
  assert.deepEqual(loadSettings({ apiBase: "http://h/", token: " t " }), { apiBase: "http://h", token: "t" });
});

test("loadSettings without config is the same origin and no token", () => {
  assert.deepEqual(loadSettings(undefined), { apiBase: "", token: "" });
});

test("loadSettings keeps only the known keys (066: nothing comes from the browser)", () => {
  assert.deepEqual(loadSettings({ apiBase: "", token: "", other: 1 }), { apiBase: "", token: "" });
});
