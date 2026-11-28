// Generate zh locale chunks (main-process CommonJS + renderer ESM)
// from zh-CN.json, mirroring the format of the existing fr chunks.
const fs = require("node:fs");

const NS = [
  "ComputerAccess", "ExternalProtocol", "about", "alert", "autoUpdater", "code",
  "couponCampaign", "desktopAuth", "dictation", "findBar", "menu", "minimumVersion",
  "moveToApplications", "notifications", "offlineBanner", "permissionErrors",
  "recorder", "sessionRecovery", "settings", "shortcuts", "surfacePicker", "tray",
  "updateOrSignIn", "windowHang", "windowRecovery",
];

const catalog = JSON.parse(fs.readFileSync("translations/shell.json", "utf8"));
for (const ns of NS) {
  if (!catalog[ns]) throw new Error(`missing namespace in zh-CN.json: ${ns}`);
}

const defs = NS.map(
  (ns) => `const ${ns} = ${JSON.stringify(catalog[ns], null, 0)};`
).join("\n");
const assembly = `const zh = {\n${NS.map((ns) => `  ${ns},`).join("\n")}\n};`;

// --- main-process chunk (CommonJS, like out/main/chunks/fr-*.js)
const cjs = [
  '"use strict";',
  'Object.defineProperty(exports, Symbol.toStringTag, { value: "Module" });',
  defs,
  assembly,
  ...NS.map((ns) => `exports.${ns} = ${ns};`),
  "exports.default = zh;",
  "",
].join("\n");
fs.writeFileSync("app-extracted/out/main/chunks/zh-i18n.js", cjs);

// --- renderer chunk (ESM, like out/renderer/assets/fr-*.js)
const esm = [
  defs,
  assembly,
  `export {\n${[...NS.map((ns) => `  ${ns},`), "  zh as default,"].join("\n")}\n};`,
  "",
].join("\n");
fs.writeFileSync("app-extracted/out/renderer/assets/zh-i18n.js", esm);

console.log(
  "wrote chunks:",
  "app-extracted/out/main/chunks/zh-i18n.js",
  "app-extracted/out/renderer/assets/zh-i18n.js"
);
