var config = require('../config');

function find(products, id) {
  if (id == null) return null;
  var key = String(id);
  for (var i = 0; i < (products || []).length; i++) {
    if (String(products[i].id) === key) return products[i];
  }
  return null;
}

exports.find = find;

// Sellable stock excludes units held for wholesale quotes
function getSellableStock(product) {
  if (!product) return 0;
  var reserved = Number(product.reserved || 0);
  return Math.max(0, Number(product.stock || 0) - reserved);
}

exports.getSellableStock = getSellableStock;

// Aggregates requested quantities by product ID and validates sellable availability.
// returns {ok: true} or {ok: false, msg: '...'}
exports.check = function (products, items) {
  var requested = {};
  var order = [];

  for (var i = 0; i < (items || []).length; i++) {
    var it = items[i];
    var itemId = it.id != null ? it.id : it.productId;
    var p = find(products, itemId);
    if (!p) return { ok: false, msg: 'Unknown product ' + itemId };

    var qty = Number(it.qty);
    if (!Number.isInteger(qty) || qty < 1) {
      return { ok: false, msg: 'Invalid quantity for ' + p.name };
    }

    var key = String(p.id);
    if (requested[key] == null) {
      requested[key] = 0;
      order.push(p);
    }
    requested[key] += qty;
  }

  for (var j = 0; j < order.length; j++) {
    var prod = order[j];
    var sellable = getSellableStock(prod);
    var totalQty = requested[String(prod.id)];
    if (totalQty > sellable) {
      return {
        ok: false,
        msg: prod.name + ' is out of stock (' + sellable + ' sellable available)'
      };
    }
  }
  return { ok: true };
};

// Deducts committed order quantities from physical stock
exports.reserve = function (products, items) {
  for (var i = 0; i < (items || []).length; i++) {
    var itemId = items[i].id != null ? items[i].id : items[i].productId;
    var p = find(products, itemId);
    var qty = Number(items[i].qty);
    if (p && Number.isFinite(qty) && qty > 0) {
      p.stock = Math.max(0, Number(p.stock || 0) - qty);
    }
  }
};

// Restores cancelled order quantities back to physical stock
exports.release = function (products, items) {
  for (var i = 0; i < (items || []).length; i++) {
    var itemId = items[i].id != null ? items[i].id : items[i].productId;
    var p = find(products, itemId);
    var qty = Number(items[i].qty);
    if (!p || !Number.isFinite(qty) || qty <= 0) continue;
    p.stock = Number(p.stock || 0) + qty;
  }
};

exports.summarize = function (products) {
  var totalSkus = products.length;
  var outOfStockCount = 0;
  var lowStockCount = 0;
  var totalValuation = 0;

  for (var i = 0; i < products.length; i++) {
    var p = products[i];
    var sellable = getSellableStock(p);
    var reorder = p.reorderLevel || config.inventory.defaultReorderLevel;

    totalValuation += Number(p.stock || 0) * Number(p.price || 0);
    if (sellable === 0) {
      outOfStockCount++;
    } else if (sellable <= reorder) {
      lowStockCount++;
    }
  }

  return {
    totalSkus: totalSkus,
    outOfStockCount: outOfStockCount,
    lowStockCount: lowStockCount,
    totalValuation: Math.round(totalValuation * 100) / 100
  };
};
