// Extract the SPA's inline English catalogs from the hashed spa-*.js bundle.
// Output: en-spa-main.json (32 namespaces) and en-spa-shared.json ({Shared}).
const fs = require("node:fs");

const SPA_CANDIDATES = fs.readdirSync("app-extracted/out/renderer/assets")
  .filter((n) => n.startsWith("spa-") && n.endsWith(".js"));
if (SPA_CANDIDATES.length !== 1) throw new Error(`expected one spa-*.js, got ${SPA_CANDIDATES}`);
const SRC = "app-extracted/out/renderer/assets/" + SPA_CANDIDATES[0];
const src = fs.readFileSync(SRC, "utf8");

const mainPos = src.indexOf("const loadTranslations = createLoadTranslations(en, {");
const sharedPos = src.indexOf("const loadTranslations$1 = createLoadTranslations(en$1, {");
if (mainPos < 0 || sharedPos < 0) throw new Error("loadTranslations anchors not found");

const enPos = src.lastIndexOf("const en = {", mainPos);
const asm = src.slice(enPos, src.indexOf("};", enPos) + 2);
const namespaces = [...asm.matchAll(/([A-Za-z_$][\w$]*),?/g)].map((m) => m[1]);
const nsList = [...new Set(namespaces)].filter((n) => n !== "const" && n !== "en");
if (nsList.length < 30) throw new Error(`suspiciously few namespaces (${nsList.length}): ${nsList}`);
console.log("namespaces:", nsList.length, nsList.join(","));

function extractConst(name, before) {
  const idx = src.lastIndexOf(`const ${name} =`, before);
  if (idx < 0) throw new Error(`definition of ${name} not found`);
  let p = idx + `const ${name} =`.length;
  let m;
  while ((m = /^\s+|^\/\* @__PURE__ \*\//.exec(src.slice(p)))) p += m[0].length;
  if (src.startsWith("JSON.parse(`", p)) {
    const bt = src.indexOf("`", p + "JSON.parse(".length);
    const end = src.indexOf("`)", bt + 1);
    const json = src.slice(bt + 1, end);
    return Function(`"use strict"; return (JSON.parse(\`${json}\`));`)();
  }
  if (src[p] === "{") {
    let depth = 0, inStr = null, esc = false;
    for (let i = p; i < src.length; i++) {
      const ch = src[i];
      if (inStr) {
        if (esc) esc = false;
        else if (ch === "\\") esc = true;
        else if (ch === inStr) inStr = null;
        continue;
      }
      if (ch === '"' || ch === "'" || ch === "`") { inStr = ch; continue; }
      if (ch === "{") depth++;
      else if (ch === "}") { depth--; if (depth === 0) return Function(`"use strict"; return (${src.slice(p, i + 1)});`)(); }
    }
  }
  throw new Error(`unsupported const form for ${name}`);
}

const main = {};
for (const ns of nsList) main[ns] = extractConst(ns, enPos);
fs.writeFileSync("en-spa-main.json", JSON.stringify(main, null, 1));

const sharedPosEn1 = src.lastIndexOf("const en$1 = {", sharedPos);
const shared = { Shared: extractConst("Shared", sharedPosEn1) };
fs.writeFileSync("en-spa-shared.json", JSON.stringify(shared, null, 1));

let count = (o) => typeof o === "string" ? 1 : Object.values(o).reduce((a, v) => a + count(v), 0);
console.log("main namespaces:", Object.keys(main).length, "strings:", count(main));
console.log("shared strings:", count(shared));
