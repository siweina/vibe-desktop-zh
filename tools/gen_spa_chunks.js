// Merge translated SPA batches and generate the two SPA zh chunks (ESM),
// mirroring the format of fr-Dok5gcxe.js / fr-BCbca_XW.js.
const fs = require("node:fs");

function deepMerge(target, patch) {
  for (const [k, v] of Object.entries(patch)) {
    if (v && typeof v === "object" && !Array.isArray(v) && target[k] && typeof target[k] === "object") {
      deepMerge(target[k], v);
    } else {
      target[k] = v;
    }
  }
  return target;
}

function loadJSON(p) { return JSON.parse(fs.readFileSync(p, "utf8")); }

function assertSameShape(a, b, path = "") {
  if (typeof a !== typeof b) throw new TypeError(`type mismatch at ${path}`);
  if (a && typeof a === "object") {
    const ka = Object.keys(a).sort(), kb = Object.keys(b).sort();
    if (JSON.stringify(ka) !== JSON.stringify(kb)) {
      throw new Error(`key mismatch at ${path}: ${ka} vs ${kb}`);
    }
    for (const k of ka) assertSameShape(a[k], b[k], `${path}/${k}`);
  }
}

// --- main catalog: merge 5 batches into 32 namespaces
const enMain = loadJSON("en-spa-main.json");
const zhMain = {};
for (let i = 1; i <= 5; i++) {
  deepMerge(zhMain, loadJSON(`spa-batches/zh-main-${i}.json`));
}
assertSameShape(enMain, zhMain);

const nsMain = Object.keys(enMain);
const mainChunk = [
  ...nsMain.map((ns) => `const ${ns} = ${JSON.stringify(zhMain[ns])};`),
  `const zh = {\n${nsMain.map((ns) => `  ${ns},`).join("\n")}\n};`,
  `export {\n${[...nsMain.map((ns) => `  ${ns},`), "  zh as default,"].join("\n")}\n};`,
  "",
].join("\n");
fs.writeFileSync("app-extracted/out/renderer/assets/zh-spa-main.js", mainChunk);

// --- shared catalog: merge 2 partial Shared trees
const enShared = loadJSON("en-spa-shared.json");
const zhShared = { Shared: {} };
for (let i = 1; i <= 2; i++) {
  deepMerge(zhShared, loadJSON(`spa-batches/zh-shared-${i}.json`));
}
assertSameShape(enShared, zhShared);

const sharedChunk = [
  `const Shared = ${JSON.stringify(zhShared.Shared)};`,
  "const zh = {\n  Shared\n};",
  "export {\n  Shared,\n  zh as default\n};",
  "",
].join("\n");
fs.writeFileSync("app-extracted/out/renderer/assets/zh-spa-shared.js", sharedChunk);

let count = (o) => typeof o === "string" ? 1 : Object.values(o).reduce((a, v) => a + count(v), 0);
console.log(
  "wrote zh-spa-main.js (" + nsMain.length + " ns, " + count(zhMain) + " strings),",
  "zh-spa-shared.js (" + count(zhShared) + " strings)"
);
