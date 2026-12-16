// n8n Code node: "Parse CSV attachments"
// Mode: Run Once for All Items. Language: JavaScript.
//
// Input:  items from the Gmail Trigger with "Download Attachments" on
//         (binary properties attachment_0, attachment_1, ...).
// Output: one item per CSV attachment:
//         { source_file, gmail_message_id, row_count, rows_json }
//         rows_json is a JSON array of row objects keyed by the raw CSV
//         headers. stage_file() in PostgreSQL does everything else
//         (file type, duplicate check, header renaming, insert).
//
// Kept in Git so the logic is reviewed and versioned like other code;
// paste it into the Code node.

const items = $input.all();
const out = [];

for (let i = 0; i < items.length; i++) {
  const item = items[i];
  const messageId = item.json.id || null;

  for (const [key, bin] of Object.entries(item.binary || {})) {
    const name = bin.fileName || '';
    if (!name.toLowerCase().endsWith('.csv')) continue; // skip signatures, images, ...

    const buffer = await this.helpers.getBinaryDataBuffer(i, key);
    const rows = parseCsv(buffer.toString('utf8'));
    if (rows.length === 0) {
      throw new Error(`Attachment ${name} has a header but no data rows`);
    }
    out.push({
      json: {
        source_file: name,
        gmail_message_id: messageId,
        row_count: rows.length,
        rows_json: JSON.stringify(rows),
      },
      pairedItem: { item: i }, // links back to the email, so later nodes can read its id
    });
  }
}

return out;

// Minimal RFC 4180 CSV parser: handles quoted fields, "" escapes, CRLF/LF,
// a UTF-8 byte-order mark and a missing final newline. All values stay text.
function parseCsv(text) {
  text = text.replace(/^﻿/, '');
  const records = [];
  let field = '';
  let record = [];
  let inQuotes = false;

  for (let p = 0; p < text.length; p++) {
    const c = text[p];
    if (inQuotes) {
      if (c === '"' && text[p + 1] === '"') { field += '"'; p++; }
      else if (c === '"') { inQuotes = false; }
      else { field += c; }
    } else if (c === '"') {
      inQuotes = true;
    } else if (c === ',') {
      record.push(field); field = '';
    } else if (c === '\n' || c === '\r') {
      if (c === '\r' && text[p + 1] === '\n') p++;
      record.push(field); field = '';
      records.push(record); record = [];
    } else {
      field += c;
    }
  }
  if (field !== '' || record.length > 0) { record.push(field); records.push(record); }

  const nonEmpty = records.filter(r => r.some(v => v.trim() !== ''));
  if (nonEmpty.length === 0) return [];
  const headers = nonEmpty[0].map(h => h.trim());
  return nonEmpty.slice(1).map((r, n) => {
    if (r.length !== headers.length) {
      throw new Error(`CSV row ${n + 2} has ${r.length} fields, expected ${headers.length}`);
    }
    return Object.fromEntries(headers.map((h, k) => [h, r[k]]));
  });
}
