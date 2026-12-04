// Kichik grafiklar kutubxonasi: o'lchamga moslashadi (ResizeObserver), sichqoncha bilan qiymatlarni
// ko'rsatadi (tooltip) va bosiladi. Tashqi kutubxona va internet talab qilmaydi.
const Charts = (() => {
  const css = name => getComputedStyle(document.body).getPropertyValue(name).trim();
  const fmt = (v, d = 2) => Number(v).toLocaleString("ru-RU", { minimumFractionDigits: d, maximumFractionDigits: d });

  function mount(el, render, onClick) {
    if (el._chart) { el._chart.render = render; el._chart.onClick = onClick; el._chart.draw(); return el._chart; }
    el.classList.add("chart");
    const cv = document.createElement("canvas"), tip = document.createElement("div");
    tip.className = "tip";
    el.append(cv, tip);
    const st = { el, cv, tip, render, onClick, hover: null, layout: null };
    st.draw = () => {
      const r = window.devicePixelRatio || 1, w = el.clientWidth, h = el.clientHeight;
      if (!w || !h) return;
      cv.width = w * r; cv.height = h * r; cv.style.width = w + "px"; cv.style.height = h + "px";
      const ctx = cv.getContext("2d");
      ctx.setTransform(r, 0, 0, r, 0, 0);
      ctx.font = "12px Segoe UI";
      st.layout = st.render(ctx, w, h, st.hover) || {};
      const t = st.layout.tip;
      if (t && st.hover) {
        tip.innerHTML = t.html; tip.style.opacity = 1;
        const tw = tip.offsetWidth, th = tip.offsetHeight;
        tip.style.left = Math.min(Math.max(t.x + 14, 4), w - tw - 4) + "px";
        tip.style.top = Math.min(Math.max(t.y - th - 10, 4), h - th - 4) + "px";
      } else tip.style.opacity = 0;
      cv.style.cursor = st.layout.clickable ? "pointer" : "default";
    };
    new ResizeObserver(() => st.draw()).observe(el);
    cv.addEventListener("mousemove", e => { const b = cv.getBoundingClientRect(); st.hover = { x: e.clientX - b.left, y: e.clientY - b.top }; st.draw(); });
    cv.addEventListener("mouseleave", () => { st.hover = null; st.draw(); });
    cv.addEventListener("click", () => { if (st.onClick && st.layout && st.layout.hit != null) st.onClick(st.layout.hit); });
    el._chart = st;
    st.draw();
    return st;
  }

  function axisY(ctx, w, h, pad, min, max, yfmt) {
    ctx.strokeStyle = css("--line"); ctx.fillStyle = css("--muted"); ctx.textAlign = "right"; ctx.lineWidth = 1;
    for (let k = 0; k <= 4; k++) {
      const v = min + (max - min) * k / 4, y = h - pad.b - (h - pad.t - pad.b) * k / 4;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.fillText(yfmt ? yfmt(v) : fmt(v, max < 10 ? 1 : 0), pad.l - 8, y + 4);
    }
  }

  // chiziqli grafik: series = [{name, data, color, width, fill}]
  function line(el, o) {
    return mount(el, (ctx, w, h, hov) => {
      const pad = { l: o.padL || 44, r: 12, t: 10, b: 26 };
      const vals = o.series.flatMap(s => s.data).filter(v => v != null);
      const min = o.min ?? 0, max = Math.max(...vals, o.hline || 0) * 1.08 || 1;
      axisY(ctx, w, h, pad, min, max, o.yfmt);
      const n = o.labels.length;
      const X = i => pad.l + (w - pad.l - pad.r) * i / Math.max(n - 1, 1), Y = v => h - pad.b - (h - pad.t - pad.b) * (v - min) / (max - min);
      const ticks = Math.max(2, Math.floor((w - pad.l) / 90)), step = Math.ceil(n / ticks);
      ctx.fillStyle = css("--muted"); ctx.textAlign = "center";
      o.labels.forEach((l, i) => { if (i % step == 0) ctx.fillText(o.xfmt ? o.xfmt(l) : l, X(i), h - 8); });
      if (o.hline) {
        ctx.strokeStyle = o.hlineColor || "#ef476f"; ctx.setLineDash([6, 4]);
        ctx.beginPath(); ctx.moveTo(pad.l, Y(o.hline)); ctx.lineTo(w - pad.r, Y(o.hline)); ctx.stroke(); ctx.setLineDash([]);
      }
      o.series.forEach(s => {
        if (s.fill) {
          const g = ctx.createLinearGradient(0, pad.t, 0, h - pad.b);
          g.addColorStop(0, s.color + "55"); g.addColorStop(1, s.color + "00");
          const idx = s.data.map((v, i) => v == null ? -1 : i).filter(i => i >= 0);
          if (idx.length) { ctx.beginPath(); idx.forEach((i, j) => j ? ctx.lineTo(X(i), Y(s.data[i])) : ctx.moveTo(X(i), Y(s.data[i])));
          ctx.lineTo(X(idx[idx.length - 1]), Y(min)); ctx.lineTo(X(idx[0]), Y(min)); ctx.fillStyle = g; ctx.fill(); }
        }
        ctx.strokeStyle = s.color; ctx.lineWidth = s.width || 1.6; ctx.lineJoin = "round"; ctx.setLineDash(s.dash || []);
        ctx.beginPath(); let pen = false;
        s.data.forEach((v, i) => { if (v == null) { pen = false; return; } pen ? ctx.lineTo(X(i), Y(v)) : ctx.moveTo(X(i), Y(v)); pen = true; });
        ctx.stroke(); ctx.setLineDash([]);
      });
      (o.points || []).forEach(p => { ctx.fillStyle = p.color || "#ffb703"; ctx.beginPath(); ctx.arc(X(p.i), Y(p.v), 4, 0, 7); ctx.fill(); });
      if (o.marker != null) { ctx.fillStyle = "#ffb703"; ctx.beginPath(); ctx.arc(X(o.marker), Y(o.series[0].data[o.marker]), 7, 0, 7); ctx.fill(); }
      if (!hov || hov.x < pad.l) return {};
      const i = Math.max(0, Math.min(n - 1, Math.round((hov.x - pad.l) / (w - pad.l - pad.r) * (n - 1))));
      ctx.strokeStyle = css("--muted"); ctx.lineWidth = 1; ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(X(i), pad.t); ctx.lineTo(X(i), h - pad.b); ctx.stroke(); ctx.setLineDash([]);
      o.series.forEach(s => { if (s.data[i] == null) return; ctx.fillStyle = s.color; ctx.beginPath(); ctx.arc(X(i), Y(s.data[i]), 4, 0, 7); ctx.fill(); });
      const rows = o.series.filter(s => s.data[i] != null).map(s => `<div><i style="background:${s.color}"></i>${s.name}: <b>${o.vfmt ? o.vfmt(s.data[i]) : fmt(s.data[i])}</b></div>`).join("");
      return { tip: { x: X(i), y: hov.y, html: `<div class="tt">${o.tfmt ? o.tfmt(o.labels[i]) : o.labels[i]}</div>${rows}` }, hit: i, clickable: !!o.clickable };
    }, o.onClick);
  }

  // ustunli grafik: series = [{name, data, color}], horizontal - gorizontal ustunlar
  function bars(el, o) {
    return mount(el, (ctx, w, h, hov) => {
      const n = o.labels.length, k = o.series.length, vals = o.series.flatMap(s => s.data), max = Math.max(...vals) * 1.12 || 1;
      let hit = null, tipPos = null;
      if (o.horizontal) {
        const left = o.padL || Math.min(220, w * 0.38), rowH = (h - 6) / n, bh = Math.min(22, rowH * 0.62);
        o.labels.forEach((l, i) => {
          const y = i * rowH + (rowH - bh) / 2, bw = (w - left - 56) * o.series[0].data[i] / max;
          const on = hov && hov.y >= i * rowH && hov.y < (i + 1) * rowH;
          if (on) { hit = i; tipPos = { x: left + bw, y }; ctx.fillStyle = css("--hover"); ctx.fillRect(0, i * rowH, w, rowH); }
          ctx.fillStyle = css("--ink"); ctx.textAlign = "right"; ctx.fillText(l, left - 10, y + bh * 0.72);
          ctx.fillStyle = css("--track"); ctx.beginPath(); ctx.roundRect(left, y, w - left - 56, bh, 6); ctx.fill();
          ctx.fillStyle = o.series[0].colors ? o.series[0].colors[i] : o.series[0].color;
          ctx.beginPath(); ctx.roundRect(left, y, Math.max(bw, 4), bh, 6); ctx.fill();
          ctx.fillStyle = css("--muted"); ctx.textAlign = "left";
          ctx.fillText(o.vfmt ? o.vfmt(o.series[0].data[i]) : fmt(o.series[0].data[i]), left + bw + 8, y + bh * 0.72);
        });
      } else {
        const pad = { l: 44, r: 10, t: 10, b: 28 };
        axisY(ctx, w, h, pad, 0, max, o.yfmt);
        const slot = (w - pad.l - pad.r) / n, bw = Math.min(46, slot * 0.76 / k);
        o.labels.forEach((l, i) => {
          const x0 = pad.l + slot * i + (slot - bw * k) / 2;
          const on = hov && hov.x >= pad.l + slot * i && hov.x < pad.l + slot * (i + 1);
          if (on) { hit = i; ctx.fillStyle = css("--hover"); ctx.fillRect(pad.l + slot * i, pad.t, slot, h - pad.t - pad.b); }
          o.series.forEach((s, j) => {
            const bh = (h - pad.t - pad.b) * s.data[i] / max;
            ctx.fillStyle = s.colors ? s.colors[i] : s.color;
            ctx.beginPath(); ctx.roundRect(x0 + bw * j, h - pad.b - bh, bw - 3, bh, [5, 5, 0, 0]); ctx.fill();
            if (k <= 2 && bw > 22) {
              ctx.fillStyle = css("--ink"); ctx.textAlign = "center"; ctx.font = "bold 11px Segoe UI";
              ctx.fillText(o.vfmt ? o.vfmt(s.data[i]) : fmt(s.data[i]), x0 + bw * j + (bw - 3) / 2, h - pad.b - bh - 6);
              ctx.font = "12px Segoe UI";
            }
          });
          ctx.fillStyle = css("--muted"); ctx.textAlign = "center"; ctx.fillText(l, pad.l + slot * i + slot / 2, h - 9);
          if (on) tipPos = { x: pad.l + slot * i + slot / 2, y: pad.t + 30 };
        });
      }
      if (hit == null) return {};
      const rows = o.series.map(s => `<div><i style="background:${s.colors ? s.colors[hit] : s.color}"></i>${s.name}: <b>${o.vfmt ? o.vfmt(s.data[hit]) : fmt(s.data[hit])}</b></div>`).join("");
      const extra = o.note ? `<div class="tn">${o.note(hit)}</div>` : "";
      return { tip: { ...tipPos, html: `<div class="tt">${o.labels[hit]}</div>${rows}${extra}` }, hit, clickable: !!o.onClick };
    }, o.onClick);
  }

  // halqa diagramma: items = [{label, value, color}]
  function donut(el, o) {
    return mount(el, (ctx, w, h, hov) => {
      const total = o.items.reduce((s, x) => s + x.value, 0), legendW = w > 420 ? w * 0.42 : 0;
      if (!total) { ctx.strokeStyle = css("--track"); ctx.lineWidth = 26; ctx.beginPath(); ctx.arc(w / 2, h / 2, Math.min(w, h) / 2 - 20, 0, 7); ctx.stroke();
        ctx.fillStyle = css("--muted"); ctx.textAlign = "center"; ctx.fillText("Ma'lumot yo'q", w / 2, h / 2 + 4); return {}; }
      const cx = (w - legendW) / 2, cy = h / 2, R = Math.min((w - legendW) / 2, h / 2) - 8, r0 = R * 0.62;
      let a = -Math.PI / 2, hit = null;
      const ang = hov ? (Math.atan2(hov.y - cy, hov.x - cx) + 2.5 * Math.PI) % (2 * Math.PI) : null;
      const dist = hov ? Math.hypot(hov.x - cx, hov.y - cy) : 0;
      o.items.forEach((it, i) => {
        const da = 2 * Math.PI * it.value / total, start = (a + Math.PI / 2 + 2 * Math.PI) % (2 * Math.PI);
        const on = hov && dist > r0 && dist < R + 8 && ang >= start && ang < start + da;
        if (on) hit = i;
        ctx.beginPath(); ctx.arc(cx, cy, on ? R + 6 : R, a, a + da); ctx.arc(cx, cy, r0, a + da, a, true);
        ctx.fillStyle = it.color; ctx.fill(); a += da;
      });
      ctx.textAlign = "center"; ctx.fillStyle = css("--ink"); ctx.font = "bold 22px Segoe UI";
      const c = hit == null ? { v: total, t: o.centerLabel || "jami" } : { v: o.items[hit].value, t: o.items[hit].label };
      ctx.fillText(fmt(c.v, 0), cx, cy + 4); ctx.font = "12px Segoe UI"; ctx.fillStyle = css("--muted"); ctx.fillText(c.t, cx, cy + 22);
      if (legendW) {
        o.items.forEach((it, i) => {
          const y = cy - o.items.length * 22 + i * 44 + 14, x = w - legendW + 10;
          ctx.fillStyle = it.color; ctx.beginPath(); ctx.roundRect(x, y - 11, 14, 14, 3); ctx.fill();
          ctx.textAlign = "left"; ctx.fillStyle = css("--ink"); ctx.font = (hit === i ? "bold " : "") + "13px Segoe UI";
          ctx.fillText(it.label, x + 22, y); ctx.font = "12px Segoe UI"; ctx.fillStyle = css("--muted");
          ctx.fillText(`${fmt(it.value, 0)} · ${fmt(100 * it.value / total, 1)} %`, x + 22, y + 17);
        });
      }
      if (hit == null) return {};
      const it = o.items[hit];
      return { tip: { x: hov.x, y: hov.y, html: `<div class="tt">${it.label}</div><div>${fmt(it.value, 0)} ta · ${fmt(100 * it.value / total, 1)} %</div>${o.hint ? `<div class="tn">${o.hint}</div>` : ""}` }, hit, clickable: !!o.onClick };
    }, o.onClick);
  }

  // yarim doira ko'rsatkich (0..1)
  function gauge(el, o) {
    return mount(el, (ctx, w, h) => {
      const cx = w / 2, cy = h - 12, R = Math.min(w / 2 - 16, h - 26);
      ctx.lineCap = "round"; ctx.lineWidth = Math.max(12, R * 0.17);
      ctx.strokeStyle = css("--track"); ctx.beginPath(); ctx.arc(cx, cy, R, Math.PI, 2 * Math.PI); ctx.stroke();
      ctx.strokeStyle = o.color; ctx.beginPath(); ctx.arc(cx, cy, R, Math.PI, Math.PI + Math.PI * Math.max(o.value, 0.01)); ctx.stroke();
      ctx.fillStyle = css("--ink"); ctx.textAlign = "center"; ctx.font = `bold ${Math.round(R * 0.34)}px Segoe UI`;
      ctx.fillText(fmt(o.value * 100, 1) + "%", cx, cy - R * 0.18);
      ctx.font = "12px Segoe UI"; ctx.fillStyle = css("--muted"); ctx.fillText(o.label || "", cx, cy);
      return {};
    });
  }

  return { line, bars, donut, gauge, fmt };
})();
