// Python ilovasi shu worker ichida ishlaydi; sahifadan kelgan /api/ so'rovlari unga uzatiladi.
const CDN = 'https://cdn.jsdelivr.net/pyodide/v0.29.4/full/';
importScripts(CDN + 'pyodide.js');
let py, handle;
const say = text => postMessage({ stage: text });

const ready = (async () => {
  say('Python yuklanmoqda…');
  py = await loadPyodide({ indexURL: CDN });
  say('Kutubxonalar yuklanmoqda…');
  await py.loadPackage(['numpy', 'pandas', 'scipy', 'scikit-learn', 'lightgbm', 'joblib', 'fastapi', 'micropip']);
  const pip = ['holidays==0.109'];
  if (pip.length) await py.pyimport('micropip').install(pip);
  say('Model va ma\'lumotlar yuklanmoqda…');
  const zip = await (await fetch('app.zip')).arrayBuffer();
  py.unpackArchive(zip, 'zip', { extractDir: '/demo' });
  say('Ilova ishga tushmoqda…');
  await py.runPythonAsync(await (await fetch('boot.py')).text());
  handle = py.globals.get('handle');
  postMessage({ ready: true });
})();
ready.catch(e => postMessage({ failed: String(e) }));

onmessage = async ({ data }) => {
  const { id, method, path, query, body, type } = data;
  try {
    await ready;
    const res = await handle(method, path, query, new Uint8Array(body), type);
    const [status, headers, bytes] = res.toJs();
    res.destroy();
    const out = bytes.slice().buffer;
    postMessage({ id, status, headers, body: out }, [out]);
  } catch (e) {
    postMessage({ id, error: String(e) });
  }
};
