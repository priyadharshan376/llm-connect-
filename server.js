var express = require('express');
var bodyParser = require('body-parser');
var path = require('path');

var config = require('./config');
var pkg = require('./package.json');
var store = require('./lib/store');
var orders = require('./lib/orders');
var invoice = require('./lib/invoice');

var productRoutes = require('./routes/products');
var orderRoutes = require('./routes/orders');
var customerRoutes = require('./routes/customers');
var reportRoutes = require('./routes/reports');

var app = express();

// Baseline security headers
app.use(function (req, res, next) {
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('X-Frame-Options', 'DENY');
  res.setHeader('Referrer-Policy', 'strict-origin-when-cross-origin');
  next();
});

app.use(bodyParser.json({ limit: '1mb' }));
app.use(express.static(path.join(__dirname, 'public')));

app.get('/api/health', function (req, res) {
  res.json({ ok: true, version: pkg.version });
});

app.use('/api', productRoutes);
app.use('/api', orderRoutes);
app.use('/api', customerRoutes);
app.use('/api', reportRoutes);

// Printable HTML invoice view for the accountant
app.get('/orders/:id/invoice', function (req, res) {
  var id = String(req.params.id || '').trim();
  if (!/^\d+$/.test(id)) return res.status(400).send('Invalid order ID');
  var db = store.read();
  var o = orders.get(db, id);
  if (!o) return res.status(404).send('Order not found');
  res.send(invoice.render(o));
});

// Unknown API route handler
app.use('/api', function (req, res) {
  res.status(404).json({ error: 'API endpoint not found' });
});

// Error handler (handles malformed JSON payloads and unexpected errors cleanly)
app.use(function (err, req, res, next) {
  if (err && (err.type === 'entity.parse.failed' || err instanceof SyntaxError && err.status === 400)) {
    return res.status(400).json({ error: 'Invalid JSON request body' });
  }
  console.error(err);
  res.status(500).json({ error: 'Internal server error' });
});

if (require.main === module) {
  app.listen(config.port, function () {
    console.log('ShopLedger listening on http://localhost:' + config.port);
  });
}

module.exports = app;
