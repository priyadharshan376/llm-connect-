# ShopLedger repository guide

## Project overview

ShopLedger is a Node.js and Express application for shop billing, inventory, customer credit (khata), printable invoices, and GST reconciliation. The browser UI is under `public/`; the API and invoice route are configured in `server.js`; business logic is under `lib/`; JSON data is stored in `data/db.json`.

## Running locally

Install dependencies with `npm install` and start the server with `npm start`. The app listens on port 3000 by default; `PORT` can override it. Run tests with `npm test` (uses `node --test`).

## Main code paths

- `routes/orders.js`: order listing, creation (validating quantities/modes/statuses and merging duplicate lines), and cancellation.
- `routes/reports.js`: pricing preview, dashboard, GST reconciliation, and env-gated admin export API.
- `lib/pricing.js`: subtotal, coupon discount allocation (with last-line rounding reconciliation), and order GST totals.
- `lib/tax.js`: shared `round2`, GST rate resolution from HSN slabs (and 0% GST support), and CGST/SGST splitting.
- `lib/invoice.js`: delegates invoice figure calculation to `lib/pricing.js` and renders escaped printable HTML.
- `lib/reports.js`: dashboard summaries and comparison of invoice figures to stored order totals.
- `lib/store.js`: atomic temp-file-and-rename reads/writes for `data/db.json` (overridable via `SHOPLEDGER_DB_FILE`) and audit entries.
- `lib/dates.js`: Indian `DD/MM/YYYY` display formatting and ISO `YYYY-MM-DD` normalization/comparison.
- `lib/orders.js`, `lib/inventory.js`, and `lib/ledger.js`: order lifecycle, sellable stock & restoration, and numeric customer credit logic.

## Data and behavior notes

`data/db.json` is the app's live local data store. Requests that create/cancel orders or record settlements write to it; avoid running such operations against data you need to preserve (use `SHOPLEDGER_DB_FILE` in tests). `lib/invoice.js` shares `lib/pricing.js` as the single source of truth for GST, coupon caps, and totals.

## Change guidance

Keep changes focused on the requested task. Preserve the existing CommonJS and Express style unless the task calls for a broader migration. Before changing calculations, trace the affected API route, business logic, persisted order fields, and UI/report consumers.
