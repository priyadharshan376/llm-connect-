const assert = require("node:assert/strict");
const fs = require("node:fs"), vm = require("node:vm");
const source = fs.readFileSync(require("node:path").join(__dirname, "../static/agent.js"), "utf8");
const helpers = source.split("// BEGIN WEB BUILD HELPERS")[1].split("// END WEB BUILD HELPERS")[0];
const audit = source.slice(source.indexOf("async function readAgentFile("), source.indexOf("async function runWebBuild("));
const files = {
  "index.html": '<html><button id="save">Save</button></html>',
  "app.js": "document.getElementById('wrong');",
  "styles.css": "button { color: red; }"
};
const ctx = vm.createContext({ agentPost: async (_, body) => body.action === "list_files"
  ? { entries: Object.keys(files).map(name => ({ name, directory: false })) }
  : { content: files[body.path] } });
vm.runInContext(helpers + "\n" + audit, ctx);
(async () => {
  let result = await ctx.auditWebProject("/project", {});
  assert.ok(result.issues.some(x => x.includes("wrong")));
  assert.ok(result.issues.some(x => x.includes("event handlers")));
  files["app.js"] = "document.getElementById('save').addEventListener('click', save);";
  result = await ctx.auditWebProject("/project", {});
  assert.equal(result.issues.length, 0);
  console.log("Web audit checks passed");
})().catch(err => { console.error(err); process.exitCode = 1; });
