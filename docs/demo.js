// GitHub Pages demosi: /api/ so'rovlarini brauzer ichidagi Python ilovasiga yo'naltiradi.
(() => {
  const worker = new Worker('worker.js');
  const waiting = new Map();
  let seq = 0, stage = 'Yuklanmoqda…', cover, label, done = false;

  const paint = () => { if (label) label.textContent = stage; if (done && cover) cover.remove(); };

  worker.onmessage = ({ data }) => {
    if (data.stage) stage = data.stage;
    else if (data.ready) done = true;
    else if (data.failed) { stage = 'Demo yuklanmadi. Internetni tekshirib, sahifani yangilang.'; console.error(data.failed); }
    else {
      const p = waiting.get(data.id); waiting.delete(data.id);
      if (data.error) p.reject(new TypeError(data.error));
      else p.resolve(new Response([204, 304].includes(data.status) ? null : data.body, { status: data.status, headers: data.headers }));
    }
    paint();
  };

  const realFetch = window.fetch.bind(window);
  window.fetch = async (input, init = {}) => {
    if (typeof input !== 'string' || !input.startsWith('/api/')) return realFetch(input, init);
    const url = new URL(input, 'http://demo');
    const source = init.body == null ? null : new Response(init.body);
    const body = source ? await source.arrayBuffer() : new ArrayBuffer(0);
    const type = new Headers(init.headers || {}).get('content-type') || (source && source.headers.get('content-type')) || 'application/octet-stream';
    return new Promise((resolve, reject) => {
      const id = ++seq;
      waiting.set(id, { resolve, reject });
      worker.postMessage({ id, method: (init.method || 'GET').toUpperCase(), path: url.pathname, query: url.search.slice(1), body, type }, [body]);
    });
  };

  // yuklab olish havolalari
  document.addEventListener('click', async e => {
    const a = e.target.closest && e.target.closest('a[href^="/api/"]');
    if (!a) return;
    e.preventDefault();
    const res = await fetch(a.getAttribute('href'));
    const blob = await res.blob();
    const cd = res.headers.get('content-disposition') || '';
    const m = cd.match(/filename\*=utf-8''([^;]+)/i) || cd.match(/filename="?([^";]+)/i);
    const type = res.headers.get('content-type') || '';
    const save = Object.assign(document.createElement('a'), {
      href: URL.createObjectURL(blob),
      download: m ? decodeURIComponent(m[1]) : 'natija.' + (type.includes('html') ? 'html' : type.includes('json') ? 'json' : 'csv'),
    });
    document.body.append(save); save.click(); save.remove();
  }, true);

  addEventListener('DOMContentLoaded', () => {
    cover = document.createElement('div');
    cover.id = 'demoCover';
    cover.innerHTML = '<style>#demoCover{position:fixed;inset:0;z-index:99999;display:grid;place-content:center;justify-items:center;gap:18px;padding:24px;text-align:center;background:#0b1020;color:#eef;font:500 18px/1.5 system-ui,sans-serif}' +
      '#demoCover i{width:46px;height:46px;border:5px solid #ffffff30;border-top-color:#22d3ee;border-radius:50%;animation:demoSpin 1s linear infinite}@keyframes demoSpin{to{transform:rotate(360deg)}}#demoCover small{color:#9aa3c7;max-width:420px;font-size:14px}</style>' +
      '<i></i><b></b><small>Demo to\'liq brauzeringiz ichida ishlaydi. Birinchi ochilish 1 daqiqagacha davom etishi mumkin. Yuklagan faylingiz hech qayerga yuborilmaydi.</small>';
    label = cover.querySelector('b');
    document.body.append(cover);
    const badge = document.createElement('div');
    badge.textContent = 'DEMO · brauzerda ishlaydi';
    badge.style.cssText = 'position:fixed;right:10px;bottom:10px;z-index:9999;padding:5px 10px;border-radius:99px;background:#0b1020d9;color:#7dd3fc;font:700 11px system-ui;pointer-events:none';
    document.body.append(badge);
    paint();
  });
})();
