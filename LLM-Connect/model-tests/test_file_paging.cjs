const assert = require("node:assert/strict");
const fs = require("node:fs"), vm = require("node:vm");
const source = fs.readFileSync(require("node:path").join(__dirname, "../static/agent.js"), "utf8");
const reader = source.slice(source.indexOf("async function readAgentFile("), source.indexOf("async function auditWebProject("));
const ctx = vm.createContext({});
vm.runInContext(reader, ctx);
(async () => {
  const lines = Array.from({ length: 650 }, (_, i) => ".item" + i + " { color: red; } ".repeat(4) + "\n");
  const calls = [];
  const result = await ctx.readAgentFile("project", "styles.css", {}, async (_, body) => {
    calls.push(body.start_line);
    return { total_lines: lines.length, content: lines.slice(body.start_line - 1, body.start_line + 199).join("").slice(0, 24000) };
  });
  assert.equal(result, lines.join(""));
  assert.ok(calls.length > 3);
  console.log("Large file paging checks passed");
})().catch(err => { console.error(err); process.exitCode = 1; });
