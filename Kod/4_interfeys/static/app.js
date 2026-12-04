// EnergoPrognoz - interfeys mantig'i
const $ = id => document.getElementById(id);
const api = url => fetch(url).then(r => r.json());
const F = Charts.fmt;
const COLORS = { "Naive": "#6c7a89", "Mavsumiy naive": "#9b8ea8", "LightGBM": "#3a86ff", "XGBoost": "#2ec4b6", "LSTM": "#ffb703", "GRU": "#ff4d6d" };
const HNAME = { 1: "1 soat", 24: "1 kun", 168: "1 hafta" };
const PAGES = [
  ["Boshqaruv paneli", "Iste'mol, prognoz va ogohlantirishlar bir joyda"],
  ["Prognoz", "Haqiqiy iste'mol va modellar prognozi"],
  ["Cho'qqi monitoringi", "Cho'qqi yuklamadan 24 soat oldin ogohlantirish"],
  ["Modellar", "Oltita modelning test natijalari (2010-yil)"],
  ["Ma'lumotlar", "Dataset va tozalash haqida"],
  ["Jonli prognoz", "Yangi ma'lumot kelishi bilan avtomatik tozalash va prognoz"],
];
const MIN = "2010-01-01", MAX = "2010-11-18";
let S = null, BEST = {}, DH = 24, FH = 24;
const shown = new Set(["LightGBM", "XGBoost", "LSTM", "GRU"]);
const kpi = (accent, title, value, note, page) => `<div class="kpi" style="--accent:${accent}" ${page != null ? `onclick="show(${page})"` : ""}><span>${title}</span><b>${value}</b><small>${note}</small></div>`;
const shortTime = t => t.slice(5, 10).split("-").reverse().join(".") + " " + t.slice(11, 16);
const dayLabel = t => t.slice(8, 10) + "." + t.slice(5, 7) + " " + t.slice(11, 13) + ":00";

function shiftDate(input, days) {
  const d = new Date(input.value); d.setDate(d.getDate() + days);
  const v = d.toISOString().slice(0, 10);
  input.value = v < MIN ? MIN : v > MAX ? MAX : v;
}
function segment(id, onChange) {
  document.querySelectorAll(`#${id} button`).forEach(b => b.onclick = () => {
    document.querySelectorAll(`#${id} button`).forEach(x => x.classList.toggle("on", x == b)); onChange(+b.dataset.h);
  });
}

document.querySelectorAll("#menu a").forEach(a => a.onclick = () => show(+a.dataset.p));
function show(i) {
  document.querySelectorAll(".page").forEach((p, j) => p.classList.toggle("on", i == j));
  document.querySelectorAll("#menu a").forEach(a => a.classList.toggle("on", +a.dataset.p == i));
  [$("title").textContent, $("subtitle").textContent] = PAGES[i];
  history.replaceState(null, "", "#" + i);
  if (i == 1) drawForecast(); if (i == 2) drawPeaks(); if (i == 5) loadLive();
}

// ---------------- jonli prognoz (avtomatik rejim) ----------------
let LIVE_STAMP = null;
function toast(html) { const t = $("toast"); t.innerHTML = html; t.classList.add("show"); setTimeout(() => t.classList.remove("show"), 4500); }

function renderLive(d) {
  const next = d.demo.find(x => !x.yuklangan);
  $("demoBtn").disabled = !next;
  $("demoBtn").textContent = next ? `▶ Demo: ${next.nom.replace("istemol_", "").replace(".csv", "").replaceAll("_", ".")} ma'lumotini yuborish` : "✓ Barcha demo kunlar yuborilgan";
  $("demoBtn").dataset.name = next ? next.nom : "";
  $("lKpis").innerHTML = [
    kpi("#00c2e0", "Keyingi soat prognozi", F(d.keyingi_soat.kw, 2) + " kW", dayLabel(d.keyingi_soat.time)),
    kpi("#ff4d6d", "Ertangi eng yuqori yuklama", F(d.kun_maksimum.kw, 2) + " kW", "soat " + d.kun_maksimum.time.slice(11, 16)),
    kpi("#3a86ff", "Keyingi 24 soat iste'mol", F(d.kun_jami_kwh, 1) + " kVt·soat", "prognoz qilingan jami"),
    kpi("#ffb703", "Cho'qqi ogohlantirishlari", d.ogohlantirishlar.length, d.ogohlantirishlar.length ? "soat: " + d.ogohlantirishlar.slice(0, 4).map(a => a.time.slice(11, 13)).join(", ") + (d.ogohlantirishlar.length > 4 ? "..." : "") : "keyingi 24 soatda yo'q"),
  ].join("");
  $("lSub").textContent = `Oxirgi ma'lumot: ${dayLabel(d.oxirgi_malumot)} · ob-havo: ${d.ob_havo_manbasi} · yangilandi: ${d.yangilandi.slice(11)}`;
  const n1 = d.otgan.time.length, labels = [...d.otgan.time, ...d.hafta.time];
  const pad = arr => [...Array(n1).fill(null), ...arr];
  const day = pad(d.kun.kw.concat(Array(d.hafta.kw.length - d.kun.kw.length).fill(null)));
  day[n1 - 1] = d.otgan.kw[n1 - 1];
  const week = pad(d.hafta.kw); week[n1 - 1] = d.otgan.kw[n1 - 1];
  Charts.line($("cLive"), {
    labels, xfmt: t => t.slice(8, 10) + "." + t.slice(5, 7), tfmt: dayLabel, vfmt: v => F(v, 2) + " kW", hline: d.choqqi_chegarasi,
    series: [{ name: "Haqiqiy", data: [...d.otgan.kw, ...Array(d.hafta.kw.length).fill(null)], color: "#e7eef7", width: 1.8 },
             { name: "7 kunlik prognoz", data: week, color: "#ffb703", width: 1.4, dash: [5, 4] },
             { name: "24 soatlik prognoz", data: day, color: "#3a86ff", width: 2.6, fill: true }],
    points: d.ogohlantirishlar.map(a => ({ i: labels.indexOf(a.time), v: a.kw, color: "#ff4d6d" })).filter(p => p.i >= 0),
  });
  $("lState").innerHTML = `Holat: <span class="ok">● avtomatik rejim yoqilgan</span><br>Tarixdagi ma'lumot: <b>${F(d.tarix_soatlar, 0)} soat</b> · navbatda: <b>${d.kutilmoqda}</b> fayl`;
  const yes = v => v ? `<span class="bad">${v}</span>` : "0";
  $("tLog").innerHTML = "<thead><tr><th>Fayl</th><th>Vaqt</th><th>Holat</th><th>Qatorlar</th><th>NaN / ?</th><th>Takror</th><th>Noto'g'ri</th><th>To'ldirilgan soat</th><th>Keyingi soat</th></tr></thead><tbody>" +
    (d.jurnal.length ? d.jurnal.map(e => e.holat == "muvaffaqiyatli"
      ? `<tr><td><b>${e.fayl}</b></td><td>${e.vaqt.slice(11)}</td><td><span class="ok">✓ ishlandi</span></td><td>${F(e.qatorlar, 0)}</td><td>${yes(e.nan)}</td><td>${yes(e.takrorlar)}</td><td>${yes(e.notogri_qiymat)}</td><td>${e.bosh_soat_oldin - e.bosh_soat_keyin}</td><td>${F(e.keyingi_soat_kw, 2)} kW</td></tr>`
      : `<tr><td><b>${e.fayl}</b></td><td>${e.vaqt.slice(11)}</td><td colspan="7"><span class="bad">✗ xato: ${e.xabar}</span></td></tr>`).join("")
      : `<tr><td colspan="9" style="color:var(--muted)">Hali yangi fayl kelmagan. Demo tugmasini bosing yoki faylni yuklang.</td></tr>`) + "</tbody>";
}

async function loadLive(force) {
  const d = await api("/api/live");
  if (force || d.yangilandi != LIVE_STAMP) {
    if (LIVE_STAMP && d.yangilandi != LIVE_STAMP && d.jurnal[0]) toast(`🔄 Yangi ma'lumot avtomatik ishlandi: <b>${d.jurnal[0].fayl}</b>`);
    LIVE_STAMP = d.yangilandi; renderLive(d);
  }
}

async function sendLive(url, body) {
  ["demoBtn", "resetBtn"].forEach(id => $(id).disabled = true);
  const d = await fetch(url, { method: "POST", body }).then(r => r.json());
  LIVE_STAMP = d.yangilandi; renderLive(d);
  $("resetBtn").disabled = false;
  if (d.natija) toast(d.natija.holat == "muvaffaqiyatli"
    ? `✓ <b>${d.natija.fayl}</b> tozalandi: ${d.natija.nan} NaN, ${d.natija.takrorlar} takror, ${d.natija.notogri_qiymat} noto'g'ri qiymat. Prognoz yangilandi.`
    : `✗ ${d.natija.fayl}: ${d.natija.xabar}`);
}
$("demoBtn").onclick = () => sendLive(`/api/demo?name=${encodeURIComponent($("demoBtn").dataset.name)}`);
$("resetBtn").onclick = () => sendLive("/api/reset");
$("drop").onclick = () => $("file").click();
$("file").onchange = () => { const f = $("file").files[0]; if (f) sendLive(`/api/upload?name=${encodeURIComponent(f.name)}`, f); $("file").value = ""; };
["dragover", "dragleave", "drop"].forEach(ev => $("drop").addEventListener(ev, e => {
  e.preventDefault(); $("drop").classList.toggle("over", ev == "dragover");
  if (ev == "drop" && e.dataTransfer.files[0]) { const f = e.dataTransfer.files[0]; sendLive(`/api/upload?name=${encodeURIComponent(f.name)}`, f); }
}));
setInterval(() => { if ($("p5").classList.contains("on")) loadLive(); }, 5000);

// ---------------- boshqaruv paneli ----------------
async function drawDash() {
  const date = $("dDate").value;
  const [f, p] = await Promise.all([api(`/api/forecast?date=${date}&h=${DH}&days=7`), api(`/api/peaks?date=${date}&days=7`)]);
  const model = BEST[DH].model, alarmIdx = new Set();
  if (DH == 24) p.rows.forEach(r => { if (r.alarm) alarmIdx.add(r.time); });
  const pts = f.time.map((t, i) => alarmIdx.has(t) ? { i, v: f.models[model][i] } : null).filter(Boolean);
  $("dSub").textContent = `${model} · ${HNAME[DH]} oldingi prognoz · grafik ustiga olib boring`;
  Charts.line($("cMain"), {
    labels: f.time, xfmt: t => t.slice(8, 10) + "." + t.slice(5, 7), tfmt: dayLabel, vfmt: v => F(v, 2) + " kW", hline: S.peak.peak_kw,
    series: [{ name: "Haqiqiy", data: f.actual, color: "#e7eef7", width: 1.3 }, { name: "Prognoz (" + model + ")", data: f.models[model], color: "#3a86ff", width: 2, fill: true }],
    points: pts,
  });
  const alarms = p.rows.filter(r => r.alarm), peaks = p.rows.filter(r => r.real_peak), caught = p.rows.filter(r => r.alarm && r.real_peak).length;
  $("dMini").innerHTML = [[alarms.length, "ogohlantirish"], [peaks.length, "haqiqiy cho'qqi"], [peaks.length ? Math.round(100 * caught / peaks.length) + "%" : "—", "oldindan topildi"]]
    .map(([b, s]) => `<div><b>${b}</b><span>${s}</span></div>`).join("");
  $("dAlarms").innerHTML = alarms.length ? alarms.map(r => `<div class="arow" style="cursor:pointer" onclick="openPeak('${r.time.slice(0, 10)}')"><span>${shortTime(r.time)}</span><span>${F(r.forecast, 2)} kW</span>${r.real_peak ? '<span class="tag t-red">tasdiqlandi</span>' : '<span class="tag t-amber">yuqori yuklama</span>'}</div>`).join("")
    : `<div style="color:var(--muted);padding:10px 4px">Bu haftada ogohlantirish yo'q</div>`;
}
function openPeak(day) { $("pDate").value = day; $("pDays").value = "1"; show(2); }

function dashStatic() {
  const naive = h => S.metrics.find(m => m.model == "Naive" && m.gorizont == h).MAE;
  $("chip").innerHTML = `Eng yaxshi model: <b>${BEST[24].model}</b>`;
  $("kpis").innerHTML = [
    kpi("#00c2e0", "1 soat oldingi xato", F(BEST[1].MAE, 3) + " kW", `${BEST[1].model} · naive'dan ${F(100 * (1 - BEST[1].MAE / naive(1)), 0)}% yaxshi`, 3),
    kpi("#3a86ff", "1 kun oldingi xato", F(BEST[24].MAE, 3) + " kW", `${BEST[24].model} · naive'dan ${F(100 * (1 - BEST[24].MAE / naive(24)), 0)}% yaxshi`, 3),
    kpi("#ffb703", "1 hafta oldingi xato", F(BEST[168].MAE, 3) + " kW", `${BEST[168].model} · naive'dan ${F(100 * (1 - BEST[168].MAE / naive(168)), 0)}% yaxshi`, 3),
    kpi("#ff4d6d", "Cho'qqi chegarasi", F(S.peak.peak_kw, 2) + " kW", `cho'qqilarning ${F(S.peak.recall * 100, 0)}% i 24 soat oldin topiladi`, 2),
  ].join("");
  const hz = [1, 24, 168];
  Charts.bars($("cCompare"), {
    labels: hz.map(h => HNAME[h]), vfmt: v => F(v, 3), yfmt: v => F(v, 2),
    series: [{ name: "Naive (bazaviy)", data: hz.map(naive), color: "#41597a" }, { name: "Eng yaxshi model", data: hz.map(h => BEST[h].MAE), color: "#3a86ff" }],
    note: i => `${BEST[hz[i]].model} xatoni ${F(100 * (1 - BEST[hz[i]].MAE / naive(hz[i])), 1)}% ga kamaytiradi`,
  });
  const hours = Object.keys(S.profile);
  Charts.line($("cProfile"), {
    labels: hours.map(h => h.padStart(2, "0") + ":00"), vfmt: v => F(v, 2) + " kW",
    series: [{ name: "O'rtacha quvvat", data: Object.values(S.profile), color: "#00c2e0", width: 2.5, fill: true }],
  });
}

// ---------------- prognoz ----------------
async function drawForecast() {
  const r = await api(`/api/forecast?date=${$("fDate").value}&h=${FH}&days=${$("fDays").value}`);
  const models = ["LightGBM", "XGBoost", "LSTM", "GRU"];
  $("fSub").textContent = `${HNAME[FH]} oldingi prognozlar · ${r.time.length} soat`;
  Charts.line($("cForecast"), {
    labels: r.time, xfmt: t => t.slice(8, 10) + "." + t.slice(5, 7), tfmt: dayLabel, vfmt: v => F(v, 2) + " kW",
    series: [{ name: "Haqiqiy", data: r.actual, color: "#e7eef7", width: 1.8 }, ...models.filter(m => shown.has(m)).map(m => ({ name: m, data: r.models[m], color: COLORS[m] }))],
  });
  $("fLegend").innerHTML = `<span><i style="background:#e7eef7"></i>Haqiqiy</span>` + models.map(m =>
    `<label><input type="checkbox" ${shown.has(m) ? "checked" : ""} onchange="this.checked?shown.add('${m}'):shown.delete('${m}');drawForecast()"><i style="background:${COLORS[m]}"></i>${m}</label>`).join("");
  const mae = m => r.actual.reduce((s, a, i) => s + Math.abs(a - r.models[m][i]), 0) / r.actual.length;
  const best = models.reduce((a, b) => mae(a) < mae(b) ? a : b);
  $("fStats").innerHTML = models.map(m => kpi(COLORS[m], `${m} · shu davrdagi xato`, F(mae(m), 3) + " kW", m == best ? "🏆 shu davrda eng aniq" : "o'rtacha absolyut xato")).join("");
}

// ---------------- cho'qqi monitoringi ----------------
async function drawPeaks() {
  const r = await api(`/api/peaks?date=${$("pDate").value}&days=${$("pDays").value}`);
  const rows = r.rows, alarms = rows.filter(x => x.alarm), real = rows.filter(x => x.real_peak), caught = rows.filter(x => x.alarm && x.real_peak).length;
  $("pSub").textContent = `${r.model} · ogohlantirish chegarasi ${F(r.alarm_kw, 2)} kW · cho'qqi > ${F(r.peak_kw, 2)} kW · qizil nuqta — tasdiqlangan, sariq — tasdiqlanmagan ogohlantirish`;
  Charts.line($("cPeaks"), {
    labels: rows.map(x => x.time), xfmt: t => t.slice(8, 10) + "." + t.slice(5, 7) + " " + t.slice(11, 13) + "h", tfmt: dayLabel, vfmt: v => F(v, 2) + " kW", hline: r.peak_kw,
    series: [{ name: "Haqiqiy", data: rows.map(x => x.actual), color: "#e7eef7", width: 1.6 }, { name: "Prognoz (24 soat oldin)", data: rows.map(x => x.forecast), color: "#3a86ff", width: 2, fill: true }],
    points: rows.map((x, i) => x.alarm ? { i, v: x.forecast, color: x.real_peak ? "#ff4d6d" : "#ffb703" } : null).filter(Boolean),
  });
  $("pKpis").innerHTML = [
    kpi("#ffb703", "Ogohlantirishlar", alarms.length, "soat"),
    kpi("#ff4d6d", "Haqiqiy cho'qqilar", real.length, `iste'mol > ${F(r.peak_kw, 2)} kW`),
    kpi("#2ec4b6", "Oldindan topildi", real.length ? `${caught} / ${real.length}` : "—", "cho'qqi soatlari"),
    kpi("#3a86ff", "Tasdiqlangan ogohlantirish", alarms.length ? Math.round(100 * caught / alarms.length) + " %" : "—", "aniqlik (precision)"),
  ].join("");
}

// ---------------- modellar va ma'lumotlar ----------------
function staticPages() {
  const models = [...new Set(S.metrics.map(r => r.model))], hz = [1, 24, 168], cols = ["#00c2e0", "#3a86ff", "#ffb703"];
  Charts.bars($("cMae"), {
    labels: models.map(m => m.replace("Mavsumiy naive", "Mavs. naive")), vfmt: v => F(v, 3), yfmt: v => F(v, 2),
    series: hz.map((h, j) => ({ name: HNAME[h], data: models.map(m => S.metrics.find(r => r.model == m && r.gorizont == h).MAE), color: cols[j] })),
  });
  $("tMetrics").innerHTML = "<thead><tr><th>Gorizont</th><th>Model</th><th>MAE</th><th>RMSE</th><th>MAPE</th></tr></thead><tbody>" +
    S.metrics.map(r => `<tr class="${BEST[r.gorizont].model == r.model ? "best" : ""}"><td>${HNAME[r.gorizont]}</td><td>${BEST[r.gorizont].model == r.model ? "🏆 " : ""}${r.model}</td><td>${F(r.MAE, 3)}</td><td>${F(r.RMSE, 3)}</td><td>${F(r.MAPE, 1)} %</td></tr>`).join("") + "</tbody>";
  const d = S.dataset, c = S.cleaning;
  $("dKpis").innerHTML = [
    kpi("#3a86ff", "Daqiqalik o'lchovlar", F(d.rows_minute, 0), "2006–2010"),
    kpi("#ff4d6d", "Bo'sh (NaN) o'lchovlar", F(d.nan_share_pct, 2) + " %", F(d.nan_rows, 0) + " qator"),
    kpi("#00c2e0", "Soatlik qatorlar", F(c.hours_total, 0), `bo'sh soatlar: ${c.nan_hours_before} → ${c.nan_hours_after}`),
    kpi("#ffb703", "Modeldagi belgilar", c.n_features, "lag, oyna, ob-havo, kalendar"),
  ].join("");
  const months = ["Yan", "Fev", "Mar", "Apr", "May", "Iyn", "Iyl", "Avg", "Sen", "Okt", "Noy", "Dek"];
  Charts.bars($("cMonth"), { labels: months, vfmt: v => F(v, 2), yfmt: v => F(v, 1), series: [{ name: "O'rtacha quvvat, kW", data: Object.values(S.by_month), color: "#3a86ff" }] });
  $("tData").innerHTML = [
    ["Iste'mol", "UCI · Individual household electric power consumption"], ["Ob-havo", "Open-Meteo arxivi (Sceaux, Fransiya)"],
    ["Davr", d.start.slice(0, 10) + " — " + d.end.slice(0, 10)], ["Fayl hajmi", F(d.file_mb, 1) + " MB"],
    ["O'qitish / validatsiya / test", `${F(c.train, 0)} / ${F(c.val, 0)} / ${F(c.test, 0)}`], ["Cho'qqi chegarasi", `${F(c.peak_kw, 2)} kW (90-persentil)`],
  ].map(([a, b]) => `<tr><td style="color:var(--muted)">${a}</td><td>${b}</td></tr>`).join("");
}

// ---------------- boshqaruv elementlari ----------------
segment("dSeg", h => { DH = h; drawDash(); });
segment("fSeg", h => { FH = h; drawForecast(); });
$("dPrev").onclick = () => { shiftDate($("dDate"), -7); drawDash(); };
$("dNext").onclick = () => { shiftDate($("dDate"), 7); drawDash(); };
$("dDate").onchange = drawDash;
$("fPrev").onclick = () => { shiftDate($("fDate"), -+$("fDays").value); drawForecast(); };
$("fNext").onclick = () => { shiftDate($("fDate"), +$("fDays").value); drawForecast(); };
$("fDate").onchange = drawForecast; $("fDays").onchange = drawForecast;
$("pPrev").onclick = () => { shiftDate($("pDate"), -+$("pDays").value); drawPeaks(); };
$("pNext").onclick = () => { shiftDate($("pDate"), +$("pDays").value); drawPeaks(); };
$("pDate").onchange = drawPeaks; $("pDays").onchange = drawPeaks;

window.addEventListener("load", async () => {
  S = await api("/api/summary");
  BEST = Object.fromEntries(S.best.map(r => [r.gorizont, r]));
  show(Number(location.hash.slice(1)) || 0);
  dashStatic(); staticPages(); drawDash();
});
