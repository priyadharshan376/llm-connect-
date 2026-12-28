var dates = require('./dates');
var tax = require('./tax');
var round2 = tax.round2;

var ALLOWED_SETTLEMENT_MODES = ['upi', 'cash', 'neft', 'card', 'bank'];

function findCustomer(db, id) {
  if (id == null || !db.customers) return null;
  var key = String(id);
  for (var i = 0; i < db.customers.length; i++) {
    if (String(db.customers[i].id) === key) return db.customers[i];
  }
  return null;
}

exports.findCustomer = findCustomer;

exports.listCustomers = function (db) {
  return (db.customers || []).map(function (c) {
    var opening = Number(c.openingBalance || 0);
    var billed = Number(c.totalBilled || 0);
    var settled = Number(c.totalSettled || 0);
    return {
      id: c.id,
      name: c.name,
      phone: c.phone,
      type: c.type || 'Retail',
      gstin: c.gstin || '',
      creditLimit: c.creditLimit || 5000,
      openingBalance: round2(opening),
      totalBilled: round2(billed),
      totalSettled: round2(settled),
      balance: round2(opening + billed - settled)
    };
  });
};

// Called when an order is placed with paymentMode === 'khata'
exports.chargeOrderToKhata = function (db, customerId, orderTotal) {
  var c = findCustomer(db, customerId);
  if (!c) return { ok: false, error: 'Customer account not found for Khata billing' };

  var total = Number(orderTotal);
  if (!Number.isFinite(total) || total < 0) {
    return { ok: false, error: 'Invalid order total for Khata billing' };
  }

  var currentBalance = round2(Number(c.openingBalance || 0) + Number(c.totalBilled || 0) - Number(c.totalSettled || 0));
  var projected = round2(currentBalance + total);

  if (c.creditLimit && projected > c.creditLimit) {
    return {
      ok: false,
      error: 'Khata credit limit exceeded for ' + c.name + ' (Limit: ₹' + c.creditLimit + ', Projected: ₹' + projected.toFixed(2) + ')'
    };
  }

  c.totalBilled = round2(Number(c.totalBilled || 0) + total);
  c.balance = round2(Number(c.openingBalance || 0) + c.totalBilled - Number(c.totalSettled || 0));
  return { ok: true, customer: c };
};

exports.reverseOrderDebit = function (db, customerId, orderTotal) {
  var c = findCustomer(db, customerId);
  if (!c) return;
  var total = Number(orderTotal);
  if (!Number.isFinite(total) || total <= 0) return;
  c.totalBilled = Math.max(0, round2(Number(c.totalBilled || 0) - total));
  c.balance = round2(Number(c.openingBalance || 0) + c.totalBilled - Number(c.totalSettled || 0));
};

// Records a customer payment settling their outstanding Khata balance
exports.recordSettlement = function (db, customerId, amount, mode, note) {
  var c = findCustomer(db, customerId);
  if (!c) return { ok: false, error: 'Customer not found' };

  var amt = round2(Number(amount));
  if (!Number.isFinite(Number(amount)) || amt <= 0) {
    return { ok: false, error: 'Settlement amount must be a positive number' };
  }

  var cleanMode = String(mode || 'upi').trim().toLowerCase();
  if (ALLOWED_SETTLEMENT_MODES.indexOf(cleanMode) === -1) {
    return { ok: false, error: 'Unsupported payment mode: ' + cleanMode };
  }

  var cleanNote = String(note == null ? '' : note).trim().slice(0, 200) || 'Khata settlement';

  // Update customer ledger totals numerically
  c.totalSettled = round2(Number(c.totalSettled || 0) + amt);
  c.balance = round2(Number(c.openingBalance || 0) + Number(c.totalBilled || 0) - c.totalSettled);

  var entry = {
    id: db.nextSettlementId++,
    customerId: c.id,
    customerName: c.name,
    date: dates.today(),
    amount: amt,
    mode: cleanMode,
    note: cleanNote
  };

  if (!db.settlements) db.settlements = [];
  db.settlements.unshift(entry);

  return {
    ok: true,
    settlement: entry,
    customer: c
  };
};
