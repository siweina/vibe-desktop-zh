// Extract the inline English catalog from a desktop bundle into en.json.
// Works by locating the `enDesktop` assembly object and resolving each
// referenced variable's definition (object literal or JSON.parse(`...`)).
const fs = require("node:fs");

const BUNDLE = process.argv[2] || "app-extracted/out/main/desktop-main.js";
const OUT = process.argv[3] || "en.json";

const src = fs.readFileSync(BUNDLE, "utf8");

// --- locate the assembly: const enDesktop = { menu, findBar, tray: tray$1, ... };
const explicit = src.indexOf("const enDesktop = {");
const asmMatch = explicit >= 0 ? null : src.match(/const (\w+) = \{\s*menu,/);
if (explicit < 0 && !asmMatch) throw new Error("enDesktop assembly not found");
const asmName = explicit >= 0 ? "enDesktop" : asmMatch[1];
const asmStart = explicit >= 0 ? explicit : src.indexOf(`const ${asmName} = {`);
const bodyStart = asmStart + `const ${asmName} = `.length; // position OF the opening '{'

function matchBraces(from, open, close) {
  let depth = 0, inStr = null, esc = false;
  for (let i = from; i < src.length; i++) {
    const ch = src[i];
    if (inStr) {
      if (esc) esc = false;
      else if (ch === "\\") esc = true;
      else if (ch === inStr) inStr = null;
      continue;
    }
    if (ch === '"' || ch === "'" || ch === "`") { inStr = ch; continue; }
    if (ch === open) depth++;
    else if (ch === close) {
      depth--;
      if (depth === 0) return i + 1;
    }
  }
  throw new Error("unbalanced braces");
}
const asmEnd = matchBraces(bodyStart, "{", "}");
const assemblySrc = src.slice(bodyStart + 1, asmEnd - 1); // inside the braces

// Parse "menu, findBar, tray: tray$1, ..." into {menu: "menu", tray: "tray$1", ...}
const refs = {};
for (const part of assemblySrc.split(",").map((s) => s.trim()).filter(Boolean)) {
  const kv = part.split(":").map((s) => s.trim());
  if (kv.length === 1) refs[kv[0]] = kv[0];
  else refs[kv[0]] = kv[1];
}

function extractExpression(varName) {
  const idx = src.indexOf(`const ${varName} =`);
  if (idx < 0) throw new Error(`definition of ${varName} not found`);
  const exprStart = idx + `const ${varName} =`.length;
  // skip over a /* @__PURE__ */ comment if present
  const exprSrc = src.slice(exprStart);
  let start = exprStart;
  let m;
  while ((m = /^\s+/.exec(src.slice(start)) || /^\/\* @__PURE__ \*\/\s*/.exec(src.slice(start)))) {
    start += m[0].length;
  }
  if (src[start] === "{") return src.slice(start, matchBraces(start, "{", "}"));
  if (src.startsWith("JSON.parse(`", start) || src.slice(start).match(/^JSON\.parse\(/)) {
    const backtick = src.indexOf("`", start);
    const end = src.indexOf("`", backtick + 1) + 1;
    return src.slice(start, src.indexOf(")", end) + 1);
  }
  throw new Error(`unsupported expression form for ${varName}: ${src.slice(start, start + 60)}`);
}

const out = {};
for (const [ns, varName] of Object.entries(refs)) {
  const expr = extractExpression(varName);
  // eslint-disable-next-line no-new-func
  out[ns] = Function(`"use strict"; return (${expr});`)();
}

fs.writeFileSync(OUT, JSON.stringify(out, null, 2));

let count = 0;
const walk = (v) => {
  if (typeof v === "string") count++;
  else if (v && typeof v === "object") Object.values(v).forEach(walk);
};
Object.values(out).forEach(walk);
console.log(`extracted ${Object.keys(out).length} namespaces, ${count} strings -> ${OUT}`);
try {
  const fr = require("./app-extracted/out/main/chunks/fr-CKmtUVJ9.js");
  const shape = (o) => JSON.stringify(o, (k, v) => (typeof v === "string" ? "" : v));
  const mism = Object.keys(out).filter((ns) => fr[ns] && shape(fr[ns]) !== shape(out[ns]));
  console.log("key-shape mismatches vs fr chunk:", mism.length ? mism.join(",") : "none");
} catch {}
