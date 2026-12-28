var tax = require('./tax');
var coupons = require('./coupons');
var round2 = tax.round2;

exports.round2 = round2;

exports.subtotal = function (items) {
  var s = 0;
  var list = items || [];
  for (var i = 0; i < list.length; i++) {
    var price = Number(list[i].price);
    var qty = Number(list[i].qty);
    if (!Number.isFinite(price) || !Number.isFinite(qty)) continue;
    s += price * qty;
  }
  return round2(s);
};

exports.discount = function (subtotal, code) {
  return coupons.calculateDiscount(subtotal, code);
};

// Apportions cart-level coupon discount proportionally across line items
// (reconciling any rounding remainder on the last positive-gross line)
// and applies item-specific HSN GST slab (5%, 12%, 18%) on post-discount taxable value.
exports.computeTotals = function (items, code) {
  var list = items || [];
  var sub = exports.subtotal(list);
  var disc = exports.discount(sub, code);
  var discountRatio = sub > 0 ? disc / sub : 0;

  var lastPositiveIdx = -1;
  for (var k = 0; k < list.length; k++) {
    if (round2(Number(list[k].price) * Number(list[k].qty)) > 0) {
      lastPositiveIdx = k;
    }
  }

  var allocatedDiscount = 0;
  var totalTax = 0;
  var lineBreakdowns = [];

  for (var i = 0; i < list.length; i++) {
    var it = list[i];
    var price = Number(it.price) || 0;
    var qty = Number(it.qty) || 0;
    var lineGross = round2(price * qty);
    var lineDiscount = 0;

    if (disc > 0 && lineGross > 0) {
      if (i === lastPositiveIdx) {
        lineDiscount = round2(disc - allocatedDiscount);
      } else {
        lineDiscount = round2(lineGross * discountRatio);
        var remaining = round2(disc - allocatedDiscount);
        if (lineDiscount > remaining) lineDiscount = remaining;
      }
      if (lineDiscount > lineGross) lineDiscount = lineGross;
      if (lineDiscount < 0) lineDiscount = 0;
      allocatedDiscount = round2(allocatedDiscount + lineDiscount);
    }

    var lineTaxable = round2(lineGross - lineDiscount);
    var rate = tax.getRateForItem(it);
    var lineTax = round2(lineTaxable * rate);

    totalTax = round2(totalTax + lineTax);
    lineBreakdowns.push({
      id: it.id,
      sku: it.sku || '',
      name: it.name,
      hsn: it.hsn || '',
      price: price,
      qty: qty,
      gstPercent: Math.round(rate * 100),
      gross: lineGross,
      discount: lineDiscount,
      taxable: lineTaxable,
      tax: lineTax,
      net: round2(lineTaxable + lineTax)
    });
  }

  var taxable = round2(sub - disc);
  var split = tax.splitCgstSgst(totalTax);

  return {
    subtotal: round2(sub),
    discount: round2(disc),
    taxable: taxable,
    tax: round2(totalTax),
    cgst: split.cgst,
    sgst: split.sgst,
    total: round2(taxable + totalTax),
    lines: lineBreakdowns
  };
};
