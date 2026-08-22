const pdfParse = require('./node_modules/pdf-parse/lib/pdf-parse.js');
const fs = require('fs');
const path = require('path');

const pdfs = [
  '../01_Support_Policy_v3_CURRENT.pdf',
  '../03_Cancellation_and_Service_Credit_SOP_v4.pdf',
  '../05_Northstar_Logistics_Enterprise_Agreement.pdf',
  '../06_LumenWorks_Service_Agreement.pdf',
];

async function main() {
  for (const p of pdfs) {
    const fullPath = path.resolve(__dirname, p);
    const dataBuffer = fs.readFileSync(fullPath);
    const data = await pdfParse(dataBuffer);
    console.log('\n\n========== ' + path.basename(p) + ' ==========');
    console.log(data.text);
  }
}

main().catch(console.error);
