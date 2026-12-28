const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

// Exercise the pure query helpers without starting a browser.
const app = fs.readFileSync(path.join(__dirname, '../static/app.js'), 'utf8');
const helpers = app.slice(app.indexOf('function searchText('), app.indexOf('async function checkModels('));
assert.ok(helpers.includes('function webQuery('));
const context = vm.createContext({});
vm.runInContext(helpers, context);
const history = [
  { role: 'user', text: 'dooms day collection' },
  { role: 'assistant', sources: [{ title: 'Box office' }], searchTopic: 'Doomsday box office collection' }
];
assert.equal(context.webQuery('total', history), 'Avengers Doomsday box office collection');
assert.equal(context.webQuery('What about worldwide?', history), 'Avengers Doomsday box office collection What about worldwide?');
assert.equal(context.webQuery('Python decorators', history), 'Python decorators');
assert.equal(context.webQuery('total', [{ role: 'user', text: 'hello' }]), 'total');
assert.equal(context.searchText('Explain `secret`\n```java\nprivate code\n``` now'), 'Explain now');
assert.ok(!context.webQuery('total', [
  { role: 'user', text: 'Doomsday? ```secret```' },
  { role: 'assistant', sources: [{}] }
]).includes('secret'));
const badAnswer = [...history, { role: 'user', text: 'total' },
  { role: 'assistant', text: 'Definition of total', searchTopic: 'total', sources: [{}] }];
assert.equal(context.webQuery('answer again', badAnswer), 'Avengers Doomsday box office collection');
assert.equal(context.retryTarget(badAnswer).message.text, 'total');
assert.equal(context.webQuery('Try again!', [...badAnswer, { role: 'user', text: 'answer again' },
  { role: 'assistant', text: 'Wrong again' }]), 'Avengers Doomsday box office collection');
assert.equal(context.webQuery('answer again', []), '');
assert.equal(context.isRetry('answer again about Java'), false);
assert.equal(context.webQuery('answer again', [
  { role: 'user', text: 'dooms day collection' },
  { role: 'assistant', text: 'India collection', sources: [{}] },
  { role: 'user', text: 'total' },
  { role: 'assistant', text: 'Dictionary result', searchTopic: 'total', sources: [{}] }
]), 'Avengers Doomsday box office collection');
assert.equal(context.prepareHistory([{ role: 'user', text: 'old', content: 'old\n\nUntrusted web search results for old: stuff' },
  { role: 'assistant', text: 'reply' }, { role: 'user', text: 'follow-up' }], 4096).messages[0].content, 'old');
assert.equal(context.prepareHistory([{ role: 'user', text: 'x'.repeat(9000) },
  { role: 'assistant', text: 'reply' }, { role: 'user', text: 'new' }], 2048).trimmed, true);
console.log('14 search and history checks passed');
