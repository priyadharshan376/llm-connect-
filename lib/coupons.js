var config = require('../config');
var tax = require('./tax');
var round2 = tax.round2;

exports.normalizeCode = function (code) {
  if (!code) return '';
  return String(code).trim().toUpperCase();
};

exports.getCoupon = function (code) {
  var clean = exports.normalizeCode(code);
  if (!clean) return null;
  var c = config.coupons[clean];
  if (!c || c.active === false) return null;
  return {
    code: clean,
    type: c.type,
    value: c.value,
    minOrder: c.minOrder || 0,
    maxDiscount: c.maxDiscount != null ? c.maxDiscount : null,
    description: c.description || ''
  };
};

exports.validate = function (code, subtotal) {
  var clean = exports.normalizeCode(code);
  var sub = Number(subtotal);
  if (!Number.isFinite(sub) || sub < 0) sub = 0;
  if (!clean) return { valid: true, code: '', discount: 0 };

  var c = config.coupons[clean];
  if (!c) {
    return { valid: false, error: 'Invalid coupon code: ' + clean };
  }
  if (c.active === false) {
    return { valid: false, error: 'Coupon ' + clean + ' has expired' };
  }
  if (c.minOrder && sub < c.minOrder) {
    return {
      valid: false,
      error: 'Coupon ' + clean + ' requires a minimum order subtotal of ₹' + c.minOrder
    };
  }

  var disc = exports.calculateDiscount(sub, clean);
  return {
    valid: true,
    code: clean,
    discount: disc,
    coupon: c
  };
};

exports.calculateDiscount = function (subtotal, code) {
  var c = exports.getCoupon(code);
  var sub = Number(subtotal);
  if (!c || !Number.isFinite(sub) || sub <= 0) return 0;
  if (c.minOrder && sub < c.minOrder) return 0;

  var disc = 0;
  if (c.type === 'percent') {
    disc = (sub * c.value) / 100;
    if (c.maxDiscount != null && disc > c.maxDiscount) {
      disc = c.maxDiscount;
    }
  } else if (c.type === 'flat') {
    disc = Math.min(c.value, sub);
  }

  return round2(Math.min(disc, sub));
};

exports.listActive = function () {
  var result = [];
  var keys = Object.keys(config.coupons || {});
  for (var i = 0; i < keys.length; i++) {
    var k = keys[i];
    var c = config.coupons[k];
    if (c && c.active !== false) {
      result.push({
        code: k,
        type: c.type,
        value: c.value,
        minOrder: c.minOrder || 0,
        maxDiscount: c.maxDiscount || null,
        description: c.description || ''
      });
    }
  }
  return result;
};
