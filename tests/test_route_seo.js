// Every route has one entry in routeSeo.js or its own pageMetadata, so none inherits the site-wide title.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");

const app = path.join(__dirname, "..", "ui", "site", "app");
const table = fs.readFileSync(path.join(app, "routeSeo.js"), "utf8");
const entries = [...table.matchAll(/^ {2}"(\/[^"]*)": \{([\s\S]*?)\n? *\},$/gm)].map((m) => ({ route: m[1], body: m[2] }));

function pageFiles(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const full = path.join(dir, e.name);
    if (e.isDirectory()) return pageFiles(full);
    return e.name === "page.js" ? [full] : [];
  });
}

test("every page declares its own metadata", () => {
  const missing = pageFiles(app).filter((file) => {
    const layout = path.join(path.dirname(file), "layout.js");
    const own = fs.readFileSync(file, "utf8") + (fs.existsSync(layout) ? fs.readFileSync(layout, "utf8") : "");
    return !/export (const metadata|async function generateMetadata|function generateMetadata|\{[^}]*metadata)/.test(own);
  });
  assert.deepEqual(missing.map((f) => path.relative(app, f)), []);
});

test("titles and descriptions are unique and of a useful length", () => {
  assert.ok(entries.length > 40, `parsed ${entries.length} entries`);
  const titles = new Set();
  const descriptions = new Set();
  for (const { route, body } of entries) {
    const title = body.match(/title: "([^"]+)"/)[1];
    const description = body.match(/description:\s*"([^"]+)"/)[1];
    assert.ok(!titles.has(title) && !descriptions.has(description), `${route}: repeated copy`);
    titles.add(title);
    descriptions.add(description);
    if (!body.includes("index: false")) {
      assert.ok(title.length >= 20 && title.length <= 70, `${route}: title of ${title.length}`);
      assert.ok(description.length >= 70 && description.length <= 170, `${route}: description of ${description.length}`);
    }
    assert.doesNotMatch(`${title} ${description}`, /accountability|snapshot|Cloudflare|GH Pages|caveat|benchmark/i, route);
  }
});
