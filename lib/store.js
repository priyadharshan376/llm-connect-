var fs = require('fs');
var path = require('path');

var DEFAULT_DB_FILE = path.join(__dirname, '..', 'data', 'db.json');

function getDbFile() {
  return process.env.SHOPLEDGER_DB_FILE || DEFAULT_DB_FILE;
}

function ensureStructure(db) {
  if (!db || typeof db !== 'object') db = {};
  if (!Array.isArray(db.products)) db.products = [];
  if (!Array.isArray(db.orders)) db.orders = [];
  if (!Array.isArray(db.customers)) db.customers = [];
  if (!Array.isArray(db.settlements)) db.settlements = [];
  if (!Array.isArray(db.auditLog)) db.auditLog = [];
  if (!db.nextOrderId) db.nextOrderId = 1001;
  if (!db.nextSettlementId) db.nextSettlementId = 501;
  return db;
}

exports.getDbFile = getDbFile;

exports.read = function () {
  var dbFile = getDbFile();
  var raw = fs.readFileSync(dbFile, 'utf8');
  var parsed = JSON.parse(raw);
  return ensureStructure(parsed);
};

// Atomic write via temp file in the same directory + rename
exports.write = function (db) {
  var dbFile = getDbFile();
  ensureStructure(db);
  var dir = path.dirname(dbFile);
  var tmpFile = path.join(dir, '.' + path.basename(dbFile) + '.' + process.pid + '.' + Date.now() + '.tmp.json');
  var payload = JSON.stringify(db, null, 2);

  try {
    fs.writeFileSync(tmpFile, payload, 'utf8');
    fs.renameSync(tmpFile, dbFile);
  } catch (err) {
    try {
      if (fs.existsSync(tmpFile)) fs.unlinkSync(tmpFile);
    } catch (_) {
      // ignore cleanup error
    }
    throw err;
  }
};

exports.appendAudit = function (db, action, details) {
  if (!Array.isArray(db.auditLog)) db.auditLog = [];
  db.auditLog.unshift({
    ts: new Date().toISOString(),
    action: String(action || ''),
    details: String(details || '').slice(0, 300)
  });
  if (db.auditLog.length > 100) {
    db.auditLog = db.auditLog.slice(0, 100);
  }
};
