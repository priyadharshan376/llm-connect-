'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const invoice = require('../lib/invoice');
const pricing = require('../lib/pricing');
const reports = require('../lib/reports');
const store = require('../lib/store');
const tax = require('../lib/tax');

test('invoice resolves HSN GST slabs identically to pricing', function () {
  const order = {
    items: [
      { id: 8, name: 'Tea', hsn: '0902', price: 140, qty: 2 },
      { id: 2, name: 'Dal', hsn: '0713', price: 165, qty: 2 }
    ],
    coupon: ''
  };

  const figures = invoice.computeInvoiceFigures(order);
  const expected = pricing.computeTotals(order.items, '');

  assert.deepEqual(figures.rows.map(function (row) { return row.gstPercent; }), [18, 5]);
  assert.equal(figures.tax, expected.tax);
  assert.equal(figures.total, expected.total);
  assert.equal(tax.round2(figures.cgst + figures.sgst), figures.tax);
});

test('tax supports explicit 0% GST rate without falling back to default', function () {
  assert.equal(tax.getRateForItem({ name: 'Exempt Salt', hsn: '2501', gstRate: 0 }), 0);
  assert.equal(tax.getSlabPercent({ name: 'Exempt Salt', hsn: '2501', gstRate: 0 }), 0);
});

test('invoice applies coupon caps, minOrder, normalization, and ignores expired coupons', function () {
  const items = [{ id: 8, name: 'Tea', hsn: '0902', price: 2000, qty: 1 }];

  // Cap enforced on pre-tax subtotal (10% of 2000 = 200, capped at 150)
  const capped = invoice.computeInvoiceFigures({ items: items, coupon: ' save10 ' });
  const expected = pricing.computeTotals(items, 'SAVE10');
  assert.equal(capped.discount, 150);
  assert.equal(capped.taxable, 1850);
  assert.equal(capped.tax, 333);
  assert.equal(capped.total, expected.total);

  // Expired coupon ignored
  const expired = invoice.computeInvoiceFigures({ items: items, coupon: 'DIWALI20' });
  assert.equal(expired.discount, 0);

  // Below minimum order ignored
  const lowOrder = invoice.computeInvoiceFigures({
    items: [{ id: 3, name: 'Poha', hsn: '1104', price: 48, qty: 2 }],
    coupon: 'FLAT50'
  });
  assert.equal(lowOrder.discount, 0);
});

test('invoice figures match HSN pricing across mixed-slab orders with coupon', function () {
  const items = [
    { id: 8, name: 'Tea', hsn: '0902', price: 2000, qty: 1 },
    { id: 1, name: 'Rice', hsn: '1006', price: 2000, qty: 1 }
  ];
  const expected = pricing.computeTotals(items, 'SAVE10');
  const actual = invoice.computeInvoiceFigures({ items: items, coupon: 'SAVE10' });

  assert.deepEqual(
    actual.rows.map(function (row) { return row.gstPercent; }),
    expected.lines.map(function (line) { return line.gstPercent; })
  );
  assert.equal(actual.discount, expected.discount);
  assert.equal(actual.tax, expected.tax);
  assert.equal(actual.total, expected.total);
});

test('pricing reconciles discount rounding drift across lines', function () {
  const items = [
    { id: 1, name: 'A', hsn: '1006', price: 100, qty: 1 },
    { id: 2, name: 'B', hsn: '1006', price: 100, qty: 1 },
    { id: 3, name: 'C', hsn: '1006', price: 100, qty: 1 }
  ];
  const res = pricing.computeTotals(items, 'FLAT50');
  const sumDisc = tax.round2(res.lines.reduce(function (acc, l) { return acc + l.discount; }, 0));
  const sumTaxable = tax.round2(res.lines.reduce(function (acc, l) { return acc + l.taxable; }, 0));

  assert.equal(res.discount, 50);
  assert.equal(sumDisc, 50);
  assert.equal(sumTaxable, res.taxable);
});

test('invoice HTML escapes untrusted text and renders CGST/SGST rows', function () {
  const html = invoice.render({
    id: 1999,
    date: '01/04/2026',
    customer: '<script>alert("xss")</script>',
    paymentMode: 'upi',
    status: 'completed',
    coupon: 'FLAT50',
    items: [{ id: 1, name: 'Rice "A" & <B>', sku: 'S1', hsn: '1006', price: 400, qty: 1 }],
    total: 367.5
  });

  assert.ok(!html.includes('<script>alert'));
  assert.ok(html.includes('&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;'));
  assert.ok(html.includes('Rice &quot;A&quot; &amp; &lt;B&gt;'));
  assert.ok(html.includes('<td>CGST</td>'));
  assert.ok(html.includes('<td>SGST</td>'));
  assert.ok(!html.includes('Accountant Reconciliation Notice'));
});

test('all active orders in data/db.json reconcile with zero variance', function () {
  const db = store.read();
  const recon = reports.getGstReconciliation(db);

  assert.equal(recon.totalChecked, 8);
  assert.equal(recon.mismatchCount, 0);
  assert.equal(recon.totalDelta, 0);
});
