var express = require('express');
var store = require('../lib/store');
var inventory = require('../lib/inventory');
var pricing = require('../lib/pricing');
var coupons = require('../lib/coupons');
var orders = require('../lib/orders');
var ledger = require('../lib/ledger');

var router = express.Router();

router.get('/orders', function (req, res) {
  var db = store.read();
  var filters = {
    status: req.query.status || 'all',
    search: req.query.search || '',
    from: req.query.from || '',
    to: req.query.to || ''
  };
  res.json(orders.list(db, filters));
});

router.get('/orders/:id', function (req, res) {
  var db = store.read();
  var o = orders.get(db, req.params.id);
  if (!o) return res.status(404).json({ error: 'Order not found' });
  res.json(o);
});

var ALLOWED_PAYMENT_MODES = ['cash', 'upi', 'khata'];
var ALLOWED_CREATE_STATUSES = ['completed', 'pending'];

router.post('/orders', function (req, res) {
  var db = store.read();
  var body = req.body || {};

  if (!Array.isArray(body.items) || !body.items.length) {
    return res.status(400).json({ error: 'Pick at least one item to place an order' });
  }

  var items = [];
  var itemsById = {};

  for (var i = 0; i < body.items.length; i++) {
    var raw = body.items[i] || {};
    var p = inventory.find(db.products, raw.id);
    if (!p) {
      return res.status(400).json({ error: 'Unknown product ID ' + raw.id });
    }
    var q = Number(raw.qty);
    if (!Number.isInteger(q) || q < 1) {
      return res.status(400).json({ error: 'Quantity for ' + p.name + ' must be a positive integer' });
    }

    var key = String(p.id);
    if (itemsById[key]) {
      itemsById[key].qty += q;
    } else {
      // hsn is stored on line items; tax slab is resolved via lib/tax.js
      var entry = {
        id: p.id,
        sku: p.sku,
        name: p.name,
        hsn: p.hsn,
        price: p.price,
        qty: q
      };
      itemsById[key] = entry;
      items.push(entry);
    }
  }

  var stock = inventory.check(db.products, items);
  if (!stock.ok) {
    return res.status(409).json({ error: stock.msg });
  }

  var sub = pricing.subtotal(items);
  var rawCoupon = coupons.normalizeCode(body.coupon);
  if (rawCoupon) {
    var checkCoupon = coupons.validate(rawCoupon, sub);
    if (!checkCoupon.valid) {
      return res.status(400).json({ error: checkCoupon.error });
    }
  }

  var paymentMode = String(body.paymentMode || 'cash').trim().toLowerCase();
  if (ALLOWED_PAYMENT_MODES.indexOf(paymentMode) === -1) {
    return res.status(400).json({ error: 'Unsupported payment mode: ' + paymentMode });
  }

  var status = String(body.status || 'completed').trim().toLowerCase();
  if (ALLOWED_CREATE_STATUSES.indexOf(status) === -1) {
    return res.status(400).json({ error: 'Invalid initial order status: ' + status });
  }

  var totals = pricing.computeTotals(items, rawCoupon);
  var customerName = String(body.customer == null ? '' : body.customer).trim().slice(0, 120) || 'Walk-in';
  var customerId = body.customerId != null && body.customerId !== '' ? Number(body.customerId) : null;

  if (customerId !== null) {
    if (!Number.isInteger(customerId) || customerId < 1) {
      return res.status(400).json({ error: 'Invalid customer ID' });
    }
    var custObj = ledger.findCustomer(db, customerId);
    if (!custObj) {
      return res.status(400).json({ error: 'Customer account not found' });
    }
    customerName = custObj.name;
  }

  if (paymentMode === 'khata') {
    if (!customerId) {
      return res.status(400).json({ error: 'Select a registered Khata customer account for credit billing' });
    }
    var khataRes = ledger.chargeOrderToKhata(db, customerId, totals.total);
    if (!khataRes.ok) {
      return res.status(409).json({ error: khataRes.error });
    }
  }

  inventory.reserve(db.products, items);

  var order = orders.add(db, {
    customer: customerName,
    customerId: customerId,
    paymentMode: paymentMode,
    status: status,
    items: items,
    coupon: rawCoupon,
    subtotal: totals.subtotal,
    discount: totals.discount,
    tax: totals.tax,
    total: totals.total
  });

  store.appendAudit(db, 'ORDER_CREATED', 'Order #' + order.id + ' (' + customerName + ') ₹' + order.total.toFixed(2));
  store.write(db);

  res.status(201).json(order);
});

router.post('/orders/:id/cancel', function (req, res) {
  var db = store.read();
  var reason = (req.body && typeof req.body.reason === 'string') ? req.body.reason : 'Cancelled from order desk';
  var result = orders.cancel(db, req.params.id, reason);

  if (!result.ok) {
    var statusCode = result.error === 'Order not found' ? 404 : 400;
    return res.status(statusCode).json({ error: result.error });
  }

  store.appendAudit(db, 'ORDER_CANCELLED', 'Order #' + result.order.id + ' cancelled');
  store.write(db);

  res.json(result.order);
});

module.exports = router;
