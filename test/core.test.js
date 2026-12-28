'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const coupons = require('../lib/coupons');
const dates = require('../lib/dates');
const inventory = require('../lib/inventory');
const ledger = require('../lib/ledger');
const orders = require('../lib/orders');
const store = require('../lib/store');
const tax = require('../lib/tax');

test('dates normalize both DD/MM/YYYY and YYYY-MM-DD to ISO YYYY-MM-DD', function () {
  assert.equal(dates.normalizeDateKey('28/12/2021'), '2021-12-28');
  assert.equal(dates.normalizeDateKey('5/1/2022'), '2022-01-05');
  assert.equal(dates.normalizeDateKey('2022-03-15'), '2022-03-15');
  assert.equal(dates.normalizeDateKey('not-a-date'), '');
  assert.equal(dates.normalizeDateKey('32/13/2022'), '');
  assert.equal(dates.compareDates('28/12/2021', '05/01/2022'), -1);
  assert.equal(dates.compareDates('15/03/2022', '15/03/2022'), 0);
  assert.equal(dates.compareDates('15/03/2022', '02/02/2022'), 1);
  assert.equal(dates.getFiscalYear('31/03/2022'), 'FY21-22');
  assert.equal(dates.getFiscalYear('01/04/2022'), 'FY22-23');
  assert.equal(dates.getFiscalYear('invalid'), '');
});

test('orders list filters accurately across months/years and sorts newest first', function () {
  const db = {
    orders: [
      { id: 1001, date: '28/12/2021', customer: 'A', status: 'completed' },
      { id: 1002, date: '05/01/2022', customer: 'B', status: 'completed' },
      { id: 1003, date: '15/03/2022', customer: 'C', status: 'completed' },
      { id: 1004, date: '15/03/2022', customer: 'D', status: 'pending' }
    ]
  };

  const all = orders.list(db, {});
  assert.deepEqual(all.map(function (o) { return o.id; }), [1004, 1003, 1002, 1001]);

  const janToFeb = orders.list(db, { from: '2022-01-01', to: '2022-02-28' });
  assert.deepEqual(janToFeb.map(function (o) { return o.id; }), [1002]);

  const sinceDec = orders.list(db, { from: '2021-12-28', to: '2022-01-10' });
  assert.deepEqual(sinceDec.map(function (o) { return o.id; }), [1002, 1001]);

  const pending = orders.list(db, { status: 'pending' });
  assert.deepEqual(pending.map(function (o) { return o.id; }), [1004]);
});

test('inventory allows buying exact last sellable unit and aggregates duplicate lines', function () {
  const products = [
    { id: 6, name: 'Ghee', stock: 1, reserved: 0, price: 450 },
    { id: 11, name: 'Chilli', stock: 4, reserved: 3, price: 220 }
  ];

  // Exact last unit allowed
  assert.deepEqual(inventory.check(products, [{ id: 6, qty: 1 }]), { ok: true });
  assert.deepEqual(inventory.check(products, [{ id: 11, qty: 1 }]), { ok: true });

  // Exceeding sellable rejected
  assert.equal(inventory.check(products, [{ id: 11, qty: 2 }]).ok, false);

  // Duplicate lines summed properly
  assert.equal(inventory.check(products, [{ id: 6, qty: 1 }, { id: 6, qty: 1 }]).ok, false);

  // Invalid quantities rejected
  assert.equal(inventory.check(products, [{ id: 6, qty: 0 }]).ok, false);
  assert.equal(inventory.check(products, [{ id: 6, qty: -1 }]).ok, false);
  assert.equal(inventory.check(products, [{ id: 6, qty: 0.5 }]).ok, false);
});

test('inventory reserve and release restore physical stock without touching reserved', function () {
  const products = [{ id: 4, name: 'Oil', stock: 10, reserved: 3, price: 190 }];
  const items = [{ id: 4, qty: 2 }];

  inventory.reserve(products, items);
  assert.equal(products[0].stock, 8);
  assert.equal(products[0].reserved, 3);

  inventory.release(products, items);
  assert.equal(products[0].stock, 10);
  assert.equal(products[0].reserved, 3);

  // Also supports legacy productId field
  inventory.reserve(products, items);
  inventory.release(products, [{ productId: 4, qty: 2 }]);
  assert.equal(products[0].stock, 10);
});

test('order cancel restores stock and reverses khata debit', function () {
  const db = {
    nextOrderId: 1001,
    products: [{ id: 1, name: 'Rice', stock: 5, reserved: 1, price: 640 }],
    customers: [{ id: 1, name: 'Meera', openingBalance: 0, totalBilled: 0, totalSettled: 0, creditLimit: 5000, balance: 0 }],
    orders: []
  };

  const charge = ledger.chargeOrderToKhata(db, 1, 672);
  assert.equal(charge.ok, true);
  inventory.reserve(db.products, [{ id: 1, qty: 1 }]);
  const ord = orders.add(db, {
    customer: 'Meera',
    customerId: 1,
    paymentMode: 'khata',
    items: [{ id: 1, name: 'Rice', qty: 1, price: 640, hsn: '1006' }],
    subtotal: 640,
    discount: 0,
    tax: 32,
    total: 672
  });

  assert.equal(db.products[0].stock, 4);
  assert.equal(db.customers[0].balance, 672);

  const cancelled = orders.cancel(db, ord.id, 'Customer changed mind');
  assert.equal(cancelled.ok, true);
  assert.equal(cancelled.order.status, 'cancelled');
  assert.equal(db.products[0].stock, 5);
  assert.equal(db.products[0].reserved, 1);
  assert.equal(db.customers[0].balance, 0);

  // Double-cancel rejected
  assert.equal(orders.cancel(db, ord.id, 'Again').ok, false);
});

test('ledger recordSettlement coerces numeric strings and prevents corruption', function () {
  const db = {
    nextSettlementId: 501,
    customers: [{ id: 1, name: 'Meera', openingBalance: 450, totalBilled: 1982.01, totalSettled: 1200, balance: 1232.01 }],
    settlements: []
  };

  const res = ledger.recordSettlement(db, 1, '500.25', 'UPI', 'Part payment');
  assert.equal(res.ok, true);
  assert.equal(res.customer.totalSettled, 1700.25);
  assert.equal(res.customer.balance, 731.76);
  assert.equal(res.settlement.amount, 500.25);
  assert.equal(res.settlement.mode, 'upi');

  // Invalid inputs rejected
  assert.equal(ledger.recordSettlement(db, 1, 'abc', 'upi', '').ok, false);
  assert.equal(ledger.recordSettlement(db, 1, 0, 'upi', '').ok, false);
  assert.equal(ledger.recordSettlement(db, 1, -100, 'upi', '').ok, false);
  assert.equal(ledger.recordSettlement(db, 1, 100, 'crypto', '').ok, false);
  assert.equal(ledger.recordSettlement(db, 999, 100, 'upi', '').ok, false);
});

test('round2 handles negative numbers symmetrically and store writes atomically', function () {
  assert.equal(tax.round2(-1.005), -1.01);
  assert.equal(tax.round2(1.005), 1.01);
  assert.equal(tax.round2(NaN), 0);

  assert.equal(coupons.calculateDiscount(200, 'FLAT50'), 0);
  assert.equal(coupons.calculateDiscount(400, 'flat50'), 50);

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'shopledger-test-'));
  const tmpFile = path.join(tmpDir, 'db.json');
  const prev = process.env.SHOPLEDGER_DB_FILE;
  process.env.SHOPLEDGER_DB_FILE = tmpFile;

  try {
    store.write({ products: [{ id: 1, name: 'Test' }], orders: [] });
    const loaded = store.read();
    assert.equal(loaded.products.length, 1);
    assert.ok(Array.isArray(loaded.customers));
    assert.ok(Array.isArray(loaded.settlements));
    assert.equal(loaded.nextOrderId, 1001);
    // No leftover temp files
    assert.deepEqual(fs.readdirSync(tmpDir), ['db.json']);
  } finally {
    if (prev === undefined) delete process.env.SHOPLEDGER_DB_FILE;
    else process.env.SHOPLEDGER_DB_FILE = prev;
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
});
