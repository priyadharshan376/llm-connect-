// Date utilities for ShopLedger (Indian DD/MM/YYYY display, ISO YYYY-MM-DD comparison)

function pad2(n) {
  return ('0' + n).slice(-2);
}

exports.today = function () {
  var d = new Date();
  return pad2(d.getDate()) + '/' + pad2(d.getMonth() + 1) + '/' + d.getFullYear();
};

// Accepts DD/MM/YYYY or YYYY-MM-DD and normalizes to ISO YYYY-MM-DD for lexicographic comparison
exports.normalizeDateKey = function (str) {
  if (!str) return '';
  var s = String(str).trim();

  var isoMatch = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s);
  if (isoMatch) {
    var iy = parseInt(isoMatch[1], 10);
    var im = parseInt(isoMatch[2], 10);
    var id = parseInt(isoMatch[3], 10);
    if (im >= 1 && im <= 12 && id >= 1 && id <= 31) {
      return isoMatch[1] + '-' + pad2(im) + '-' + pad2(id);
    }
    return '';
  }

  var dmyMatch = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(s);
  if (dmyMatch) {
    var dd = parseInt(dmyMatch[1], 10);
    var mm = parseInt(dmyMatch[2], 10);
    var yyyy = dmyMatch[3];
    if (mm >= 1 && mm <= 12 && dd >= 1 && dd <= 31) {
      return yyyy + '-' + pad2(mm) + '-' + pad2(dd);
    }
    return '';
  }

  return '';
};

exports.compareDates = function (a, b) {
  var ka = exports.normalizeDateKey(a);
  var kb = exports.normalizeDateKey(b);
  if (ka === kb) return 0;
  return ka < kb ? -1 : 1;
};

exports.getFiscalYear = function (dateStr) {
  var key = exports.normalizeDateKey(dateStr);
  if (!key) return '';
  var parts = key.split('-');
  var year = parseInt(parts[0], 10);
  var month = parseInt(parts[1], 10);
  if (month >= 4) {
    return 'FY' + String(year).slice(-2) + '-' + String(year + 1).slice(-2);
  }
  return 'FY' + String(year - 1).slice(-2) + '-' + String(year).slice(-2);
};
