const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(require("node:path").join(__dirname, "../static/agent.js"), "utf8");
const helpers = source.split("// BEGIN AGENT CONTEXT HELPERS")[1].split("// END AGENT CONTEXT HELPERS")[0];
const request = source.slice(source.indexOf("async function agentText("), source.indexOf("async function agentModel("));
const sent = [];
const context = vm.createContext({
  TextEncoder, TextDecoder, settings: { context: 2048 }, selectedModel: "test",
  connectionSettings: () => ({}),
  fetch: async (_, options) => {
    sent.push(JSON.parse(options.body));
    if (sent.length < 3) return { ok: false, json: async () => ({
      error: "the prompt is longer than the context length currently available to the model"
    }) };
    let read = false;
    return { ok: true, body: { getReader: () => ({ read: async () => {
      if (read) return { done: true };
      read = true;
      return { done: false, value: new TextEncoder().encode('{"message":{"content":"ok"},"done":true}\n') };
    } }) } };
  }
});
vm.runInContext(helpers + "\n" + request, context);
(async () => {
  const messages = [
    { role: "system", content: "Return JSON. ".repeat(500) },
    { role: "user", content: "Build a web app. ".repeat(500) },
    { role: "user", content: "File contents: " + "function x() { return 1; }\n".repeat(4000) }
  ];
  assert.equal(await context.agentText(messages, new AbortController().signal, true), "ok");
  assert.equal(sent.length, 3);
  const sizes = sent.map(r => r.messages.reduce((n, m) => n + context.estimateAgentTokens(m.content), 0));
  assert.ok(sizes[0] < 1400 && sizes[1] < sizes[0] && sizes[2] < sizes[1], sizes.join(","));
  assert.equal(sent[0].fast_mode, true);
  assert.equal(context.isAgentContextError("connection refused"), false);
  assert.ok(context.estimateAgentTokens(context.clipAgentText("日本語".repeat(1000), 100)) <= 100);
  console.log("Agent context budget and retry checks passed");
})().catch(err => { console.error(err); process.exitCode = 1; });
