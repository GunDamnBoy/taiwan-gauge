// 在銀行局「本國銀行建築貸款及購置住宅貸款餘額情形表」頁面執行（Claude in Chrome 的 javascript_tool）。
// 只在頁面裡讀附件內容，不存檔。輸出第一行是筆數與檢查碼，後面每行：民國年/月 建築貸款餘額 建築貸款逾放 房貸餘額 房貸逾放（百萬元）。
// 工具每個字串最多回傳約 1,000 字，所以結果放在 window.OUT（字串陣列，每格 22 行），請逐格讀。
const a = [...document.querySelectorAll('a')].find(a => /餘額情形表\.ods/.test(a.textContent + a.title));
const b = new Uint8Array(await (await fetch(a.href)).arrayBuffer()), v = new DataView(b.buffer);
let e = b.length - 22; while (v.getUint32(e, true) != 0x06054b50) e--;
let p = v.getUint32(e + 16, true), n = v.getUint16(e + 10, true), X = null;
for (let i = 0; i < n; i++) {
  const m = v.getUint16(p + 10, true), cs = v.getUint32(p + 20, true), nl = v.getUint16(p + 28, true), xl = v.getUint16(p + 30, true), cl = v.getUint16(p + 32, true), lo = v.getUint32(p + 42, true);
  if (new TextDecoder().decode(b.slice(p + 46, p + 46 + nl)) == 'content.xml') {
    const s = lo + 30 + v.getUint16(lo + 26, true) + v.getUint16(lo + 28, true), d = b.slice(s, s + cs);
    X = m == 0 ? new TextDecoder().decode(d) : await new Response(new Blob([d]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).text();
  }
  p += 46 + nl + xl + cl;
}
const D = new DOMParser().parseFromString(X, 'text/xml');
const T = [...D.getElementsByTagName('table:table-row')].map(r => [...r.children].flatMap(c => Array(Math.min(+(c.getAttribute('table:number-columns-repeated') || 1), 20)).fill([...c.getElementsByTagName('text:p')].map(q => q.textContent).join(''))));
const R = T.filter(r => /^\d{3}\/\d{2}/.test(r[0])).map(r => [r[0].trim(), r[1], r[2], r[4], r[5]].map((x, i) => i ? x.replace(/[, ]/g, '') : x));
const S = [1, 2, 3, 4].map(j => R.reduce((s, r) => s + +r[j], 0)), W = [1, 2, 3, 4].map(j => R.reduce((s, r, i) => s + +r[j] * (i + 1), 0));
window.OUT = []; for (let i = 0; i < R.length; i += 22) window.OUT.push(R.slice(i, i + 22).map(r => r.join(' ')).join('\n'));
`${R.length} 筆 ${R[0][0]}～${R[R.length - 1][0]}｜合計 ${S}｜加權合計 ${W}｜${window.OUT.length} 格\n欄名：${T.find(r => /日期/.test(r[0])).slice(0, 7).join('｜')}`
