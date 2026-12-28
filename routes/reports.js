var express = require('express');
var crypto = require('crypto');
var config = require('../config');
var store = require('../lib/store');
var inventory = require('../lib/inventory');
var reports = require('../lib/reports');
var pricing = require('../lib/pricing');
var coupons = require('../lib/coupons');

var router = express.Router();

function isValidAdminKey(provided, expected) {
  if (!expected || typeof provided !== 'string') return false;
  var a = Buffer.from(provided, 'utf8');
  var b = Buffer.from(String(expected), 'utf8');
  if (a.length !== b.length) return false;
  return crypto.timingSafeEqual(a, b);
}

router.get('/reports/dashboard', function (req, res) {
  var db = store.read();
  res.json({
    shop: config.shop,
    summary: reports.getDashboardSummary(db),
    recentAudit: (db.auditLog || []).slice(0, 12)
  });
});

router.get('/reports/gst-reconciliation', function (req, res) {
  var db = store.read();
  res.json(reports.getGstReconciliation(db));
});

// Cart live preview calculation for the POS drawer
router.post('/pricing/preview', function (req, res) {
  var db = store.read();
  var body = req.body || {};
  var rawItems = Array.isArray(body.items) ? body.items : [];
  var resolved = [];

  for (var i = 0; i < rawItems.length; i++) {
    var it = rawItems[i] || {};
    var p = inventory.find(db.products, it.id);
    var qty = Number(it.qty);
    if (p && Number.isFinite(qty) && qty > 0) {
      resolved.push({
        id: p.id,
        sku: p.sku,
        name: p.name,
        hsn: p.hsn,
        price: p.price,
        qty: qty
      });
    }
  }

  var sub = pricing.subtotal(resolved);
  var code = coupons.normalizeCode(body.coupon);
  var couponStatus = coupons.validate(code, sub);
  var totals = pricing.computeTotals(resolved, couponStatus.valid ? code : '');

  res.json({
    totals: totals,
    couponStatus: couponStatus
  });
});

router.get('/admin/export', function (req, res) {
  var expectedKey = process.env.ADMIN_KEY || config.adminKey;
  if (!expectedKey) {
    return res.status(503).json({ error: 'Admin export is disabled: ADMIN_KEY is not configured' });
  }
  var providedKey = req.get('X-Admin-Key') || req.query.key;
  if (!isValidAdminKey(providedKey, expectedKey)) {
    return res.status(403).json({ error: 'Forbidden' });
  }
  res.json(store.read());
});

module.exports = router;
