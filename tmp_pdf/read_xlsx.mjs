import { readFileSync } from 'fs';
import { resolve, dirname } from 'path';
import { fileURLToPath } from 'url';
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const XLSX = require('./node_modules/xlsx/xlsx.js');

const __dirname = dirname(fileURLToPath(import.meta.url));
const wb = XLSX.readFile(resolve(__dirname, '../ParcelPilot_Assessment_Data.xlsx'));
console.log('Sheet names:', wb.SheetNames);

// Print first 2 sheets in full (README + first data sheet)
for (const name of wb.SheetNames.slice(0, 4)) {
  const ws = wb.Sheets[name];
  const data = XLSX.utils.sheet_to_csv(ws);
  // Only print non-empty lines
  const lines = data.split('\n').filter(l => l.replace(/,/g, '').trim().length > 0);
  console.log(`\n===== Sheet: ${name} =====`);
  console.log(lines.join('\n'));
}
