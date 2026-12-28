'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.join(__dirname, '..');

test('config does not hardcode an admin secret', function () {
  delete process.env.ADMIN_KEY;
  const configPath = require.resolve('../config');
  delete require.cache[configPath];
  const cfg = require('../config');
  assert.equal(cfg.adminKey, null);
});

test('all JS files parse cleanly', function () {
  const relFiles = [
    'server.js',
    'config.js',
    'routes/orders.js',
    'routes/customers.js',
    'routes/products.js',
    'routes/reports.js',
    'lib/coupons.js',
    'lib/dates.js',
    'lib/inventory.js',
    'lib/invoice.js',
    'lib/ledger.js',
    'lib/orders.js',
    'lib/pricing.js',
    'lib/reports.js',
    'lib/store.js',
    'lib/tax.js',
    'public/js/app.js'
  ];

  for (const rel of relFiles) {
    const src = fs.readFileSync(path.join(ROOT, rel), 'utf8');
    assert.doesNotThrow(function () {
      new vm.Script(src, { filename: rel });
    }, 'Syntax error in ' + rel);
  }
});

test('frontend app.js escapes dynamic output and formats totalSettled', function () {
  const src = fs.readFileSync(path.join(ROOT, 'public/js/app.js'), 'utf8');
  assert.ok(src.includes('function esc(s)'));
  assert.ok(src.includes('fmtMoney(c.totalSettled)'));
  assert.ok(!src.includes('String(c.totalSettled)'));
  assert.ok(!src.includes('onclick="cancelOrder('));
  assert.ok(!src.includes('onclick="prefillSettlement('));
  assert.ok(!src.includes('onclick="stepQty('));
});

test('stray unrelated report.md is removed', function () {
  assert.equal(fs.existsSync(path.join(ROOT, 'report.md')), false);
});
