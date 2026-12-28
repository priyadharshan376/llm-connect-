const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(require("node:path").join(__dirname, "../static/agent.js"), "utf8");
const helpers = source.split("// BEGIN WEB BUILD HELPERS")[1].split("// END WEB BUILD HELPERS")[0];
const budget = source.split("// BEGIN AGENT CONTEXT HELPERS")[1].split("// END AGENT CONTEXT HELPERS")[0];
const reader = source.slice(source.indexOf("async function readAgentFile("), source.indexOf("async function auditWebProject("));
const build = source.slice(source.indexOf("async function runWebBuild("), source.indexOf("async function sendAgentMessage("));
async function run(initial, deny = false, task = "Build a web app") {
  const files = { ...initial }, writes = [], generated = [];
  const context = vm.createContext({
    DOMException, TextEncoder,
    agentPost: async (route, body) => {
      if (route === "tool" && body.action === "list_files")
        return { entries: Object.keys(files).map(name => ({ name, directory: false })) };
      if (route === "tool" && body.action === "read_file")
        return { content: files[body.path], total_lines: 1 };
      if (route === "tool" && body.action === "write_file") {
        writes.push(body.path);
        return { approval_required: true, action: "write_file", token: body.path, preview: body.content, data: body };
      }
      if (route === "tool" && body.action === "run_command") {
        assert.deepEqual(Array.from(body.argv), ["node", "--check", "script.js"]);
        return { approval_required: true, action: "run_command", token: "__check", preview: "" };
      }
      if (route === "approve") {
        const path = body.token;
        if (path === "__check") return { exit_code: 0, output: "" };
        files[path] = path === "index.html" ? "<html><head></head><body></body></html>" : "saved";
        return { written: path };
      }
      throw Error("Unexpected request");
    },
    reviewAction: async () => !deny,
    agentText: async messages => {
      const prompt = messages[1].content;
      const path = /Generate (\S+) as a/.exec(prompt)[1]; generated.push(path);
      return path === "index.html" ? "<html><head></head><body>Hello</body></html>" :
        path.endsWith(".css") ? "body { color: red; }" : "console.log('ready');";
    }
  });
  vm.runInContext(budget + "\n" + helpers + "\n" + reader + "\n" + build, context);
  assert.equal(context.isWebBuildTask("Build a browser game using HTML CSS JavaScript"), true);
  assert.equal(context.isWebBuildTask("Fix my Python script"), false);
  assert.deepEqual(Array.from(context.missingWebIds('<input id="task-input">', "document.getElementById('task-title')")), ["task-title"]);
  assert.deepEqual(Array.from(context.missingWebIds('<input id="task-input">', "document.getElementById('task-input')")), []);
  assert.ok(context.webBindingIssue('<button id="save">Save</button>', "console.log('ready')"));
  assert.equal(context.webBindingIssue('<button id="save">Save</button>', "button.addEventListener('click', save)"), "");
  const result = await context.runWebBuild("/project", task, {}, () => {});
  return { files, writes, generated, result };
}
(async () => {
  const fresh = await run({});
  assert.deepEqual(fresh.writes, ["index.html", "style.css", "script.js"]);
  assert.deepEqual(fresh.generated, ["index.html", "style.css", "script.js"]);
  const resumed = await run({ "index.html": '<html><head><link href="main.css"><script src="app.js"></script></head><body></body></html>', "main.css": "body {}" });
  assert.deepEqual(resumed.writes, ["app.js"]);
  const repaired = await run({ "index.html": '<html><head><link href="style.css"><script src="app.js"></script></head><body><input id="task-input"></body></html>',
    "style.css": "body {}", "app.js": "document.getElementById('task-title')" });
  assert.deepEqual(repaired.writes, ["app.js"]);
  const checked = await run({}, false, "Build and test a web app");
  assert.match(checked.result, /syntax check passed/);
  const denied = await run({}, true);
  assert.equal(denied.writes.length, 1);
  assert.match(denied.result, /Stopped/);
  console.log("Web build checks passed");
})().catch(error => { console.error(error); process.exitCode = 1; });
