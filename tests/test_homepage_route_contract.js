const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");

const pageSource = fs.readFileSync(
  path.join(__dirname, "..", "ui", "site", "radar", "pages", "portada.py"),
  "utf8",
);

const expectedRoutes = [
  "/citizen/",
  "/citizen/?mode=audit",
  "/citizen/leaderboards/",
  "/explorer-temas/",
  "/vote-explainer/",
  "/responsibility-explainer/",
  "/explorer-votaciones/",
  "/explorer-politico/",
  "/people/",
  "/explorer-sources/",
  "/parliamentary-accountability/",
  "/initiative-lifecycle/",
  "/calendario-electoral/",
  "/elecciones/andalucia-2026/",
  "/political-positions/",
  "/explorer/",
  "/policy-outcomes/",
];

test("homepage keeps every public entry route wired", () => {
  for (const route of expectedRoutes) {
    assert.match(pageSource, new RegExp(`"${route.replace(/[/?]/g, "\\$&")}"`));
  }
});

test("homepage does not send readers to pages whose dataset is empty", () => {
  for (const route of ["/legal-sanctions/", "/elections-behavior/"]) assert.ok(!pageSource.includes(`"${route}"`), route);
});

test("homepage leads with findings, the town finder and the voting aid", () => {
  for (const marker of ["Lo que dicen los datos oficiales", 'class="finder"', 'href="/citizen/vota/"', "accounts_map"]) {
    assert.ok(pageSource.includes(marker), marker);
  }
});

test("homepage routes avoid legacy iframe shells", () => {
  for (const routeFile of [
    "citizen/page.js",
    "citizen/leaderboards/page.js",
    "explorer/page.js",
    "explorer-politico/page.js",
    "explorer-sources/page.js",
    "explorer-temas/page.js",
    "explorer-votaciones/page.js",
    "graph/page.js",
  ]) {
    const source = fs.readFileSync(
      path.join(__dirname, "..", "ui", "site", "app", ...routeFile.split("/")),
      "utf8",
    );
    assert.doesNotMatch(source, /LegacyFrame|legacyPath|<iframe/u);
  }
});
