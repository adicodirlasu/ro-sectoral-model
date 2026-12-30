(function () {
  "use strict";

  const NODE_LABELS = {
    ro: {
      VAB_TOTAL: "VAB Total", IND: "Industrie (B–E)", B2_IND_C: "Ind. prelucrătoare (C)",
      B3_IND_BDE: "Energie & Extracție (B,D,E)", SRV_TOT: "Servicii (G–U)",
      B6_ITC: "IT&C (J62–J63)", B5_LOG: "Logistică (H)",
      B7_SRV_COM_HORECA: "Comerț & HoReCa (G,I)", B8_SRV_FIN_B2B_PUB: "Fin., B2B & Public (K–U)",
      B4_CON: "Construcții (F)", B1_AGR: "Agricultură (A)"
    },
    en: {
      VAB_TOTAL: "Total GVA", IND: "Industry (B–E)", B2_IND_C: "Manufacturing (C)",
      B3_IND_BDE: "Energy & Mining (B,D,E)", SRV_TOT: "Services (G–U)",
      B6_ITC: "IT&C (J62–J63)", B5_LOG: "Logistics (H)",
      B7_SRV_COM_HORECA: "Trade & HoReCa (G,I)", B8_SRV_FIN_B2B_PUB: "Fin., B2B & Public (K–U)",
      B4_CON: "Construction (F)", B1_AGR: "Agriculture (A)"
    }
  };
  const HIST_LABELS = {
    ro: { vab: "VAB Total, Industrie & Servicii", sectors6: "Cele 6 Sectoare Țintă", subsectors: "Sub-sectoare (Denton–RAS & Servicii)" },
    en: { vab: "Total GVA, Industry & Services", sectors6: "6 Target Sectors", subsectors: "Subsectors (Denton–RAS & Services)" }
  };

  let currentLang = "ro";

  function byId(id) { return document.getElementById(id); }

  function renderPlot(divId, figObj) {
    if (!figObj || typeof Plotly === "undefined") return;
    const el = byId(divId);
    if (!el) return;
    Plotly.react(el, figObj.data, figObj.layout, { responsive: true, displaylogo: false });
  }

  function syncSelects(lang) {
    ["fanNodeSelect", "oosSectorSelect"].forEach(function (sid) {
      const sel = byId(sid);
      if (!sel) return;
      Array.from(sel.options).forEach(function (opt) {
        if (NODE_LABELS[lang][opt.value]) opt.textContent = NODE_LABELS[lang][opt.value];
      });
    });
    const hSel = byId("histGroupSelect");
    if (hSel) {
      Array.from(hSel.options).forEach(function (opt) {
        if (HIST_LABELS[lang][opt.value]) opt.textContent = HIST_LABELS[lang][opt.value];
      });
    }
    const oosSamp = byId("oosSampleSelect");
    if (oosSamp) {
      Array.from(oosSamp.options).forEach(function (opt) {
        if (opt.value === "ex_covid") opt.textContent = lang === "en" ? "Ex-COVID (excl. 2020Q2–2021Q2)" : "Ex-COVID (excl. 2020Q2–2021Q2)";
        if (opt.value === "full_oos") opt.textContent = lang === "en" ? "Full OOS (incl. COVID-19)" : "Full OOS (incl. COVID-19)";
      });
    }
  }

  function syncBibtex(lang) {
    const bib = byId("bibText");
    if (!bib) return;
    const title = lang === "en"
      ? "  title       = {Hybrid Econometric--ML Sectoral Forecasting Model for Romania (12--24 Months)},"
      : "  title       = {Prognoza Sectorială pe Termen Scurt (12--24 Luni) în Economia României},";
    bib.textContent = [
      "@techreport{codirlasu2026rosect,",
      "  author      = {Codirlașu, Adrian},",
      title,
      "  year        = {2026},",
      "  url         = {https://adicodirlasu.github.io/ro-sectoral-model/},",
      "  note        = {MinT-Shrink, Leontief IO & Split Conformal Pipeline}",
      "}"
    ].join("\n");
  }

  function getActiveTabId() {
    const btn = document.querySelector("#dashTabs button.active");
    return btn ? btn.getAttribute("data-tab") : "t-main";
  }

  function renderActiveTab(tabId) {
    const pane = byId(tabId);
    if (!pane || typeof CHARTS_BY_LANG === "undefined") return;
    const pack = CHARTS_BY_LANG[currentLang] || CHARTS_BY_LANG.ro;
    if (tabId === "t-main") {
      renderPlot("fig_vab_fan", pack.static.fig_vab_fan);
      renderPlot("fig_sectors_6", pack.static.fig_sectors_6);
      renderPlot("fig_annual_contrib", pack.static.fig_annual_contrib);
    } else if (tabId === "t-fan") {
      const node = byId("fanNodeSelect").value;
      renderPlot("fig_node_fan", pack.fan_by_node[node]);
      renderPlot("fig_node_contrib", pack.contrib_by_node[node]);
      renderPlot("fig_conformal_widths", pack.static.fig_conformal_widths);
    } else if (tabId === "t-io") {
      renderPlot("fig_q_contrib_8", pack.static.fig_q_contrib_8);
      renderPlot("fig_leontief_L", pack.static.fig_leontief_L);
      renderPlot("fig_leontief_A", pack.static.fig_leontief_A);
    } else if (tabId === "t-hist") {
      const grp = byId("histGroupSelect").value;
      renderPlot("fig_hist_main", pack.hist[grp]);
    } else if (tabId === "t-val") {
      const samp = byId("oosSampleSelect").value;
      const sec = byId("oosSectorSelect").value;
      renderPlot("fig_oos_theil", pack.oos[samp].theil_hm);
      renderPlot("fig_oos_rmsfe", pack.oos[samp].rmsfe_by_sec[sec]);
      renderPlot("fig_oos_gain4", pack.oos[samp].gain_h4);
    }
    if (typeof Plotly !== "undefined") {
      pane.querySelectorAll(".js-plotly-plot").forEach(function (el) {
        Plotly.Plots.resize(el);
      });
    }
  }

  function updateSimulator() {
    if (typeof SIM_DATA === "undefined" || typeof Plotly === "undefined") return;
    const en = currentLang === "en";
    const sB2 = parseFloat(byId("slIndC").value);
    const sB3 = parseFloat(byId("slEng").value);
    const sB4 = parseFloat(byId("slCon").value);
    const sSrv = parseFloat(byId("slSrvIt").value);
    const sB1 = parseFloat(byId("slAgr").value);

    byId("valIndC").textContent = (sB2 >= 0 ? "+" : "") + sB2.toFixed(1) + " pp";
    byId("valEng").textContent = (sB3 >= 0 ? "+" : "") + sB3.toFixed(1) + " pp";
    byId("valCon").textContent = (sB4 >= 0 ? "+" : "") + sB4.toFixed(1) + " pp";
    byId("valSrvIt").textContent = (sSrv >= 0 ? "+" : "") + sSrv.toFixed(1) + " pp";
    byId("valAgr").textContent = (sB1 >= 0 ? "+" : "") + sB1.toFixed(1) + " pp";

    // Shock vector aligned to BOTTOM_NODES: [B1, B2, B3, B4, B5, B6, B7, B8]
    const shockVec = [sB1, sB2, sB3, sB4, sSrv * 0.45, sSrv * 1.15, sSrv * 0.70, sSrv * 0.40];
    const indSpill = [0, 0, 0, 0, 0, 0, 0, 0];
    for (let i = 0; i < 8; i++) {
      let acc = 0;
      for (let j = 0; j < 8; j++) acc += SIM_DATA.L_off[i][j] * shockVec[j];
      indSpill[i] = acc;
    }

    const periods = SIM_DATA.periods;
    const base = SIM_DATA.baseline_yoy;
    const lo90 = SIM_DATA.baseline_lo90;
    const hi90 = SIM_DATA.baseline_hi90;
    const dDir = [], dInd = [], simY = [];
    let sumDir = 0, sumInd = 0;
    for (let t = 0; t < periods.length; t++) {
      let wd = 0, wi = 0;
      for (let i = 0; i < 8; i++) {
        wd += SIM_DATA.w_bot[t][i] * shockVec[i] * SIM_DATA.persist_direct[t];
        wi += SIM_DATA.w_bot[t][i] * indSpill[i] * SIM_DATA.persist_indirect[t];
      }
      dDir.push(Number(wd.toFixed(3)));
      dInd.push(Number(wi.toFixed(3)));
      simY.push(Number((base[t] + wd + wi).toFixed(3)));
      sumDir += wd;
      sumInd += wi;
    }
    const avg27Base = (base[1] + base[2] + base[3] + base[4]) / 4.0;
    const avg27Sim = (simY[1] + simY[2] + simY[3] + simY[4]) / 4.0;
    const avg28Sim = (simY[5] + simY[6] + simY[7]) / 3.0;
    const delta27 = avg27Sim - avg27Base;
    const mult = Math.abs(sumDir) > 0.05 ? ((sumDir + sumInd) / sumDir) : 1.0;

    byId("simQ4").textContent = simY[0].toFixed(2) + "% (" + periods[0] + ")";
    byId("sim2027").textContent = (avg27Sim >= 0 ? "+" : "") + avg27Sim.toFixed(2) + "%";
    byId("sim2028").textContent = (avg28Sim >= 0 ? "+" : "") + avg28Sim.toFixed(2) + "%";
    byId("simDelta27").textContent = (delta27 >= 0 ? "+" : "") + delta27.toFixed(2) + " pp";
    byId("simMult").textContent = mult.toFixed(2) + "x";

    const traces = [
      { type: "scatter", mode: "lines", x: periods, y: lo90, line: { width: 0 }, showlegend: false, hoverinfo: "skip", xaxis: "x", yaxis: "y" },
      { type: "scatter", mode: "lines", name: en ? "Baseline Conformal 90%" : "Banda Conformal 90% Baseline", x: periods, y: hi90, fill: "tonexty", fillcolor: "rgba(30,91,136,0.14)", line: { width: 0 }, xaxis: "x", yaxis: "y" },
      { type: "scatter", mode: "lines", name: en ? "Baseline Total GVA" : "VAB Total Baseline", x: periods, y: base, line: { color: "#64748B", width: 2, dash: "dot" }, xaxis: "x", yaxis: "y" },
      { type: "scatter", mode: "lines+markers", name: en ? "Simulated Total GVA" : "VAB Total Simulat", x: periods, y: simY, line: { color: delta27 > 0.05 ? "#2E7D32" : (delta27 < -0.05 ? "#C62828" : "#1E5B88"), width: 3 }, marker: { size: 5.5 }, xaxis: "x", yaxis: "y" },
      { type: "bar", name: en ? "Direct sectoral impact" : "Impact sectorial direct", x: periods, y: dDir, marker: { color: "#1E5B88" }, xaxis: "x2", yaxis: "y2" },
      { type: "bar", name: en ? "Leontief IO spillover" : "Spillover indirect Leontief", x: periods, y: dInd, marker: { color: "#C59B27" }, xaxis: "x2", yaxis: "y2" }
    ];
    const layout = {
      title: {
        text: en
          ? "Simulated Total GVA (YoY %) — Direct Shock vs. Leontief IO Spillover"
          : "VAB Total Simulat (YoY %) — Șoc Direct vs. Propagare Indirectă Leontief",
        font: { size: 14, color: "#0B1F33" }
      },
      height: 500,
      template: "plotly_white",
      barmode: "relative",
      hovermode: "x unified",
      xaxis: { domain: [0, 1], anchor: "y", showticklabels: false },
      yaxis: { domain: [0.40, 1.0], anchor: "x", title: "YoY (%)", zeroline: true, zerolinecolor: "#64748B" },
      xaxis2: { domain: [0, 1], anchor: "y2", tickangle: -20 },
      yaxis2: { domain: [0.0, 0.31], anchor: "x2", title: en ? "Delta (pp)" : "Δ (pp)", zeroline: true, zerolinecolor: "#334155" },
      margin: { l: 55, r: 22, t: 52, b: 82 },
      legend: { orientation: "h", y: -0.22, x: 0.5, xanchor: "center", font: { size: 11 } }
    };
    Plotly.react(byId("fig_sim_main"), traces, layout, { responsive: true, displaylogo: false });
  }

  function setLanguage(lang) {
    currentLang = lang === "en" ? "en" : "ro";
    document.body.classList.remove("lang-ro", "lang-en");
    document.body.classList.add("lang-" + currentLang);
    document.documentElement.lang = currentLang;
    document.title = currentLang === "en"
      ? "RO-SECT / SEC 2010 — Romania Sectoral Forecasting Model (12–24M)"
      : "RO-SECT / SEC 2010 — Model de Prognoză Sectorială a României (12–24 Luni)";
    byId("btnLangRo").classList.toggle("active", currentLang === "ro");
    byId("btnLangEn").classList.toggle("active", currentLang === "en");
    try { localStorage.setItem("ro_sect_lang", currentLang); } catch (_e) {}
    syncSelects(currentLang);
    syncBibtex(currentLang);
    renderActiveTab(getActiveTabId());
    updateSimulator();
  }

  function bindPresets() {
    const presets = {
      btnBase: [0, 0, 0, 0, 0],
      btnRec: [-8, -6, -4, -2, 0],
      btnBoom: [2, 0, 8, 5, 0],
      btnDrought: [-1, -2, 0, -0.5, -20]
    };
    Object.keys(presets).forEach(function (bid) {
      const btn = byId(bid);
      if (!btn) return;
      btn.addEventListener("click", function () {
        const vals = presets[bid];
        byId("slIndC").value = vals[0];
        byId("slEng").value = vals[1];
        byId("slCon").value = vals[2];
        byId("slSrvIt").value = vals[3];
        byId("slAgr").value = vals[4];
        updateSimulator();
      });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    byId("btnLangRo").addEventListener("click", function () { setLanguage("ro"); });
    byId("btnLangEn").addEventListener("click", function () { setLanguage("en"); });

    document.querySelectorAll("#dashTabs button.tab-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.querySelectorAll("#dashTabs button.tab-btn").forEach(function (b) { b.classList.remove("active"); });
        document.querySelectorAll(".tab-pane").forEach(function (p) { p.classList.remove("active"); });
        btn.classList.add("active");
        const tid = btn.getAttribute("data-tab");
        byId(tid).classList.add("active");
        renderActiveTab(tid);
      });
    });

    ["fanNodeSelect", "histGroupSelect", "oosSampleSelect", "oosSectorSelect"].forEach(function (id) {
      const el = byId(id);
      if (el) el.addEventListener("change", function () { renderActiveTab(getActiveTabId()); });
    });
    ["slIndC", "slEng", "slCon", "slSrvIt", "slAgr"].forEach(function (id) {
      const el = byId(id);
      if (el) el.addEventListener("input", updateSimulator);
    });
    bindPresets();

    const copyBtn = byId("btnCopyBib");
    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        const txt = byId("bibText").textContent;
        const st = byId("copyStatus");
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(txt).then(function () {
            st.textContent = currentLang === "en" ? "Copied to clipboard!" : "Copiat în clipboard!";
            setTimeout(function () { st.textContent = ""; }, 2400);
          });
        }
      });
    }

    let saved = "ro";
    try { saved = localStorage.getItem("ro_sect_lang") || "ro"; } catch (_e) {}
    setLanguage(saved);
  });
})();
