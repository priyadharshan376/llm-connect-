# ShopLedger

Internal wholesale & retail billing, inventory, customer credit (khata), printable GST tax invoices, and reconciliation dashboard for Corner Shop.

## Features

- **POS Billing**: Live pricing preview with HSN-based GST slabs (5%, 12%, 18%), proportional coupon discount allocation with rounding reconciliation, and CGST/SGST splitting.
- **Order Register**: Search, status filter, ISO-normalized date-range filtering (`DD/MM/YYYY` & `YYYY-MM-DD`), newest-first sorting, order cancellation with stock restoration and khata debit reversal.
- **Customer Khata**: Credit limit enforcement, opening/billed/settled balance tracking, and multi-mode settlement receipts (`upi`, `cash`, `neft`, `card`, `bank`).
- **Printable Tax Invoices**: Single-source-of-truth calculation shared with order pricing, CGST/SGST breakdown, print stylesheet, and reconciliation mismatch alerts.
- **Inventory & GST Audit**: Physical vs. wholesale-reserved vs. sellable stock matrix and automated ledger-vs-invoice reconciliation.

## Getting Started

```bash
npm install
npm start
```

Open `http://localhost:3000`.

### Environment Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `3000` | HTTP server listen port |
| `ADMIN_KEY` | *(unset)* | Enables `GET /api/admin/export` (send via `X-Admin-Key` header or `?key=`) |
| `SHOPLEDGER_DB_FILE` | `data/db.json` | Overrides the JSON store path (useful for isolated tests) |

## API Endpoints

- `GET /api/health` — Service health & version
- `GET /api/products` — Product catalog (`category`, `search`)
- `GET /api/coupons` — Active promotional codes
- `GET /api/orders` — List orders (`status`, `search`, `from`, `to`)
- `GET /api/orders/:id` — Fetch single order
- `POST /api/orders` — Place an order (merges duplicate items, checks sellable stock, validates coupons & khata limit)
- `POST /api/orders/:id/cancel` — Cancel an order, restore physical stock, and reverse khata debit
- `GET /orders/:id/invoice` — Printable HTML GST tax invoice
- `GET /api/customers` — Customer khata accounts and recent settlements
- `POST /api/customers/:id/settle` — Record a khata settlement payment
- `POST /api/pricing/preview` — Live cart GST/discount preview
- `GET /api/reports/dashboard` — KPI summary and audit log
- `GET /api/reports/gst-reconciliation` — Ledger vs. invoice comparison
- `GET /api/admin/export` — Export store JSON (disabled with `503` unless `ADMIN_KEY` is set)

## Running Tests

```bash
npm test
```

Uses Node's built-in test runner (`node:test`). Tests run against temporary copies of the database and never mutate `data/db.json`.
