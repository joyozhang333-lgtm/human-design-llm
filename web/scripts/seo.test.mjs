import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { build } from "vite";

// Exercise the real two-page build without touching a production dist/ directory.
async function render(origin) {
  const previous = process.env.VITE_SITE_URL;
  try {
    process.env.VITE_SITE_URL = origin;
    const { output } = await build({ logLevel: "silent", build: { write: false, minify: false } });
    return Object.fromEntries(output.filter(file => file.type === "asset").map(file => [file.fileName, String(file.source)]));
  } finally {
    if (previous === undefined) delete process.env.VITE_SITE_URL;
    else process.env.VITE_SITE_URL = previous;
  }
}

test("public pages agree on canonical, social image, language, structured data and sitemap", async () => {
  const origin = "https://charts.example.org";
  const files = await render(origin + "/");
  const paths = ["/", "/guide/"];
  const sitemap = [...files["sitemap.xml"].matchAll(/<loc>([^<]+)<\/loc>/g)].map(match => match[1]);
  assert.deepEqual(sitemap, paths.map(path => origin + path));
  assert.ok(files["robots.txt"].includes("Sitemap: " + origin + "/sitemap.xml"));
  const png = readFileSync("public/share.png");
  assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [1200, 630]);
  for (const path of paths) {
    const html = files[path.slice(1) + "index.html"];
    const canonical = origin + path;
    assert.ok(html.includes('<link rel="canonical" href="' + canonical + '"'));
    assert.ok(html.includes('property="og:url" content="' + canonical + '"'));
    assert.ok(html.includes('property="og:image" content="' + origin + '/share.png"'));
    const data = JSON.parse(html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1]);
    assert.equal(data.url, canonical);
    assert.equal(data.inLanguage, "zh-CN");
    assert.equal(data["@type"], path === "/" ? "WebApplication" : "Article");
    assert.equal(data.description, html.match(/name="description" content="([^"]+)"/)[1]);
    assert.equal(html.match(/<h1>/g)?.length, 1);
    assert.doesNotMatch(html, /\/api\/|claim_token|chart_id|session_id|user_name|birth_date/);
  }
  assert.match(files["index.html"], /href="\/guide\/"/);
  assert.match(files["guide/index.html"], /href="\/"/);
  assert.doesNotMatch(files["guide/index.html"], /<script [^>]*src=/);
});

test("an unconfigured installation never points at another deployment", async () => {
  const files = await render("");
  assert.equal(files["sitemap.xml"], undefined);
  assert.doesNotMatch(files["robots.txt"], /Sitemap:/);
  for (const page of ["index.html", "guide/index.html"]) {
    assert.doesNotMatch(files[page], /guichu\.chat|rel="canonical"|property="og:url"|property="og:image"/);
  }
});

test("invalid origins fail before generating absolute links", async () => {
  for (const url of ["https://example.org/wrong/", "https://example.org/?x=1", "https://guest@example.org", "javascript:alert(1)"]) {
    await assert.rejects(render(url), /VITE_SITE_URL/);
  }
});
