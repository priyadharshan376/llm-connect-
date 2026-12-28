const assert = require("node:assert/strict");
const fs = require("node:fs"), vm = require("node:vm");
const source = fs.readFileSync(require("node:path").join(__dirname, "../static/agent.js"), "utf8");
const review = source.slice(source.indexOf("function reviewAction("), source.indexOf("const agentProtocol ="));
const controller = new AbortController();
const context = vm.createContext({ Promise, running: { controller, fullAccess: true } });
vm.runInContext(review, context);
(async () => {
  assert.equal(await context.reviewAction("write_file", "diff", controller.signal), true);
  // An unrelated or stopped task must never inherit full access.
  controller.abort();
  let shown = false;
  context.$ = () => ({ showModal() { shown = true; }, close() {} });
  const other = new AbortController();
  const pending = context.reviewAction("run_command", "command", other.signal);
  assert.equal(shown, true);
  other.abort();
  assert.equal(await pending, false);
  assert.equal(await context.reviewAction("write_file", "", controller.signal), false);
  console.log("Agent permission checks passed");
})().catch(err => { console.error(err); process.exitCode = 1; });
