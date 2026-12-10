// GitHub Pages demosi. Sahifa tayyor javoblar (snap.json) bilan darrov ochiladi;
// Python faqat yangi hisob-kitob kerak bo'lganda yuklanadi.
(() => {
  const realFetch = window.fetch.bind(window);
  const record = window.DEMO_RECORD ? (window.__snap = {}) : null;
  const snap = record ? Promise.resolve({}) : realFetch('snap.json').then(r => r.ok ? r.json() : {}).catch(() => ({}));
  const waiting = new Map(), journal = [], sids = new Map();
  let worker, ready, seq = 0, loaded = false, stage = 'Yuklanmoqda…', toast, label;

  const paint = () => {
    if (!document.body || !worker) return;
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'demoCover';
      toast.innerHTML = '<style>#demoCover{position:fixed;left:50%;transform:translateX(-50%);bottom:44px;z-index:99999;display:flex;gap:14px;align-items:center;width:min(460px,92vw);padding:14px 18px;border-radius:16px;background:#0b1020f2;color:#eef;box-shadow:0 12px 40px #0008;font:600 15px/1.4 system-ui,sans-serif}' +
        '#demoCover i{flex:none;width:28px;height:28px;border:4px solid #ffffff30;border-top-color:#22d3ee;border-radius:50%;animation:demoSpin 1s linear infinite}@keyframes demoSpin{to{transform:rotate(360deg)}}#demoCover small{display:block;color:#9aa3c7;font-weight:400;font-size:12.5px}</style>' +
        '<i></i><div><b></b><small>Hisob-kitob moduli bir marta yuklanadi. Yuklagan faylingiz hech qayerga yuborilmaydi.</small></div>';
      label = toast.querySelector('b');
      document.body.append(toast);
    }
    label.textContent = stage;
    if (loaded) toast.remove();
  };

  const send = req => new Promise((resolve, reject) => {
    const id = ++seq, body = req.body.slice(0);
    waiting.set(id, { resolve, reject });
    worker.postMessage({ ...req, id, body }, [body]);
  });

  const withSids = req => {
    let { path, query } = req;
    sids.forEach((now, old) => { path = path.split(old).join(now); query = query.split(old).join(now); });
    return { ...req, path, query };
  };

  // tayyor javobdan ko'rsatilgan amallarni (masalan, namuna faylni ochish) Python ichida takrorlaydi
  async function replay() {
    for (const { req, saved } of journal) {
      const res = await send(withSids(req));
      try {
        const oldSid = JSON.parse(saved).sid, newSid = (await res.json()).sid;
        if (oldSid && newSid) sids.set(oldSid, newSid);
      } catch { /* javobda sid yo'q */ }
    }
  }

  function start() {
    if (ready) return ready;
    worker = new Worker('worker.js');
    ready = new Promise((resolve, reject) => {
      worker.onmessage = ({ data }) => {
        if (data.stage) stage = data.stage;
        else if (data.ready) replay().then(() => { loaded = true; paint(); resolve(); }, reject);
        else if (data.failed) { stage = 'Modul yuklanmadi. Internetni tekshirib, sahifani yangilang.'; console.error(data.failed); reject(new TypeError(data.failed)); }
        else {
          const p = waiting.get(data.id); waiting.delete(data.id);
          if (data.error) p.reject(new TypeError(data.error));
          else p.resolve(new Response([204, 304].includes(data.status) ? null : data.body, { status: data.status, headers: data.headers }));
        }
        paint();
      };
    });
    paint();
    return ready;
  }

  window.fetch = async (input, init = {}) => {
    if (typeof input !== 'string' || !input.startsWith('/api/')) return realFetch(input, init);
    const url = new URL(input, 'http://demo');
    const method = (init.method || 'GET').toUpperCase();
    const key = init.body == null || typeof init.body === 'string' ? method + ' ' + input + ' ' + (init.body || '') : null;
    const source = init.body == null ? null : new Response(init.body);
    const body = source ? await source.arrayBuffer() : new ArrayBuffer(0);
    const type = new Headers(init.headers || {}).get('content-type') || (source && source.headers.get('content-type')) || 'application/octet-stream';
    const req = { method, path: url.pathname, query: url.search.slice(1), body, type };
    const hit = key && (await snap)[key];
    if (hit && !loaded && (!ready || method === 'GET')) {
      if (method !== 'GET') journal.push({ req, saved: hit.body });
      return new Response(hit.body, { status: 200, headers: { 'content-type': hit.type } });
    }
    await start();
    const res = await send(withSids(req));
    if (record && key && res.status === 200) record[key] = { type: res.headers.get('content-type') || 'application/json', body: await res.clone().text() };
    return res;
  };

  // yuklab olish havolalari
  document.addEventListener('click', async e => {
    const a = e.target.closest && e.target.closest('a[href^="/api/"]');
    if (!a) return;
    e.preventDefault();
    const res = await window.fetch(a.getAttribute('href'));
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
    const badge = document.createElement('div');
    badge.textContent = 'DEMO · brauzerda ishlaydi';
    badge.style.cssText = 'position:fixed;right:10px;bottom:10px;z-index:9999;padding:5px 10px;border-radius:99px;background:#0b1020d9;color:#7dd3fc;font:700 11px system-ui;pointer-events:none';
    document.body.append(badge);
    paint();
  });
})();
