import { PDFParse } from './node_modules/pdf-parse/dist/pdf-parse/esm/PDFParse.js';
import { readFileSync } from 'fs';
import { resolve, dirname, basename } from 'path';
import { fileURLToPath } from 'url';

const __dirname = dirname(fileURLToPath(import.meta.url));

const pdfs = [
  '../01_Support_Policy_v3_CURRENT.pdf',
  '../03_Cancellation_and_Service_Credit_SOP_v4.pdf',
  '../05_Northstar_Logistics_Enterprise_Agreement.pdf',
  '../06_LumenWorks_Service_Agreement.pdf',
];

async function main() {
  for (const p of pdfs) {
    const fullPath = resolve(__dirname, p);
    const buf = readFileSync(fullPath);
    const data = new Uint8Array(buf);
    // Constructor requires options with data
    const parser = new PDFParse({ data, verbosity: 0 });
    await parser.load();
    const pageCount = parser.doc.numPages;
    let fullText = '';
    for (let i = 1; i <= pageCount; i++) {
      const page = await parser.doc.getPage(i);
      const content = await page.getTextContent();
      const pageText = content.items.map(item => item.str).join(' ');
      fullText += pageText + '\n';
    }
    await parser.destroy();
    console.log('\n\n========== ' + basename(p) + ' ==========');
    console.log(fullText);
  }
}

main().catch(console.error);
