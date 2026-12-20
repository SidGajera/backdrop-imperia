import fs from "node:fs";
import path from "node:path";

const webRoot = process.cwd();
const targets = [path.join(webRoot, "src"), path.join(webRoot, "public")];
const needle = "[YOUR";
const findings = [];

function walk(dir) {
  if (!fs.existsSync(dir)) return;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const fullPath = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      walk(fullPath);
      continue;
    }
    if (!/\.(ts|tsx|js|jsx|mjs|json|txt|xml|html|css|md)$/i.test(entry.name)) {
      continue;
    }
    const content = fs.readFileSync(fullPath, "utf8");
    const lines = content.split(/\r?\n/);
    for (let i = 0; i < lines.length; i += 1) {
      if (lines[i].includes(needle)) {
        findings.push({
          file: path.relative(webRoot, fullPath).replace(/\\/g, "/"),
          line: i + 1,
          text: lines[i].trim(),
        });
      }
    }
  }
}

for (const target of targets) {
  walk(target);
}

if (findings.length > 0) {
  console.error(`ERROR: Found ${findings.length} unresolved "${needle}" placeholder(s):`);
  for (const item of findings) {
    console.error(`  ${item.file}:${item.line}  ${item.text}`);
  }
  process.exit(1);
}

console.log(`Placeholder check passed (0 "${needle}" placeholders remaining).`);
