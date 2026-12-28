var config = require('../config');

function round2(n) {
  var num = Number(n);
  if (!Number.isFinite(num)) return 0;
  var sign = num < 0 ? -1 : 1;
  return sign * Math.round((Math.abs(num) + 1e-9) * 100) / 100;
}

exports.round2 = round2;

// Resolves the GST rate (as a decimal, e.g. 0.05, 0.12, 0.18) for a product or order line item
exports.getRateForItem = function (item) {
  if (!item) return config.tax.defaultRate;

  if (typeof item.gstRate === 'number' && Number.isFinite(item.gstRate) && item.gstRate >= 0) {
    return item.gstRate > 1 ? item.gstRate / 100 : item.gstRate;
  }

  var hsnKey = item.hsn != null ? String(item.hsn).trim() : '';
  if (hsnKey && config.tax.hsnSlabs && config.tax.hsnSlabs[hsnKey] != null) {
    return config.tax.hsnSlabs[hsnKey] / 100;
  }

  return config.tax.defaultRate;
};

exports.getSlabPercent = function (item) {
  return Math.round(exports.getRateForItem(item) * 100);
};

// Intra-state Maharashtra supply splits GST equally into CGST + SGST
exports.splitCgstSgst = function (taxAmount) {
  var half = round2(taxAmount / 2);
  var remainder = round2(taxAmount - half);
  return {
    cgst: half,
    sgst: remainder
  };
};
