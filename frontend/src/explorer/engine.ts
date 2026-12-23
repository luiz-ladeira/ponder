/**
 * AOP-Wiki Explorer - the drawing engine, framework-agnostic on purpose.
 *
 * The canvas code verified standalone, moved rather than rewritten: layouts and
 * embeddings are solved offline and shipped as coordinates in
 * /aopwiki_graph_data.json, so the browser only draws. React owns one <div> and
 * calls mountExplorer(); everything inside is plain DOM.
 *
 * Two traps this file exists to document:
 *  1. Markup ids are prefixed `pex-`, so the CSS id SELECTORS are prefixed to
 *     match. Scoping rules under `.pex` without that left #main/#stage/#side
 *     matching nothing: the panel rendered, the flex chain collapsed and the
 *     canvas never got a size - with no JavaScript error to show for it.
 *  2. The stage reaches its final height only after the page is laid out, so a
 *     single resize() at mount sized the canvas while it was still short and
 *     most of the graph fell outside it. A ResizeObserver on the stage fixes it.
 *
 * The explorer carries its OWN header (brand, title, stats, search, view switch,
 * nav), so the hosting page must not render a second one above it.
 * `opts.homeHref` points the brand and About at the landing route;
 * `opts.contactEmail` fills Contact.
 *
 * The only global DOM reference left on purpose is document.body, which takes the
 * `resizing` class while the panel's drag handle is held - the cursor has to
 * change document-wide, not just inside the explorer.
 *
 * Endpoint labels are assigned one per AOP - from an organ- or tissue-level
 * adverse outcome where the AOP declares one, else from the AOP as a whole - and
 * are keyword-derived, not expert-curated.
 */
/* eslint-disable */
// @ts-nocheck

import { BAR_SEGMENT_SEPARATOR, DONUT, STATUS_BAR, barColour } from '../design/tokens'

export const EXPLORER_DATA_URL = '/aopwiki_graph_data.json'

/**
 * NV-02 — which palette a bar series is drawn in, decided here and nowhere
 * else.
 *
 * The status bars take the violet ramp, looked up by series NAME: the `col`
 * the release JSON carries for each series is a second palette shipped as
 * data, and a recolour that leaves it in place is a recolour of one of two
 * definitions.
 *
 * The assessment-level bars (`alevel`, `klevel`) keep their JSON colours,
 * which are the donut colours. That is owner decision OD-01 B and not an
 * oversight: each of those panels sits directly under a donut of the same
 * categories, and a reader matches the two by colour.
 *
 * Exported because this is the rule the acceptance test needs, and mounting
 * the whole explorer to read a fill would test the canvas, not the rule.
 */
export function segColour(g, ser) {
  return g.key === 'status' ? barColour(ser.name) : ser.col
}

/**
 * NV-03 — whether a series counts as "work already done".
 *
 * The "lift the gaps" tour step dims the completed segments and lifts the
 * rest. It found them by comparing the drawn fill to the donut green, so a
 * recolour would silently change which segments the step lifts. The answer is
 * taken from the series' ORIGINAL colour and stamped on the rect as
 * `data-done`; the tour reads the flag. The set is therefore the same set
 * before and after the recolour, which is what NV-03 asks for.
 */
export function isDoneSeries(ser) {
  return ser.col === DONUT.done
}

export const EXPLORER_CSS = ".pex *{margin:0;padding:0;box-sizing:border-box}\n.pex{display:flex;flex-direction:column;flex:1;min-height:0;min-width:0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#f6f7f4;display:flex;flex-direction:column;color:#1f2328}\n.pex #pex-header{background:#fff;border-bottom:1px solid #e4e5e0;padding:9px 18px;box-shadow:0 1px 3px rgba(31,35,40,.08);display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}\n.pex #pex-header h1{font-size:18px;letter-spacing:-.2px}\n.pex .sub{font-size:12px;color:#6b7178;max-width:600px}\n.pex .hstats{display:flex;gap:15px;font-size:12px;color:#6b7178;text-align:center}\n.pex .hstats strong{color:#3f464c;font-size:13px;display:block}\n.pex .hgroup{display:flex;align-items:center;gap:18px;flex:1}\n.pex .hctl{display:flex;align-items:center;gap:13px}\n.pex .seg{display:flex;border:1px solid #d7d9d3;border-radius:5px;overflow:hidden}\n.pex .seg button{padding:7px 14px;background:#fff;color:#3f464c;border:none;border-right:1px solid #e4e5e0;cursor:pointer;font-size:12px;font-weight:600}\n.pex .seg button:last-child{border-right:none}\n.pex .seg button:hover{background:#f0f1ee}\n.pex .seg button.active{background:#3f464c;color:#fff}\n.pex .seg.sm button{padding:6px 11px;font-size:12px;font-weight:500}\n.pex .seg.sm button.active{background:#6b7178}\n.pex #pex-entityWrap{display:none;align-items:center;gap:7px}\n.pex #pex-entityWrap.on{display:flex}\n.pex .lbl{font-size:12px;text-transform:uppercase;letter-spacing:.6px;color:#8a9097}\n.pex #pex-main{display:flex;flex:1;gap:10px;padding:10px;overflow:hidden}\n.pex #pex-stage{flex:1;background:#fff;border-radius:6px;box-shadow:0 2px 8px rgba(31,35,40,.08);position:relative;overflow:hidden}\n.pex canvas{display:block;cursor:grab}\n.pex canvas.drag{cursor:grabbing}\n.pex canvas.hot{cursor:pointer}\n.pex #pex-side{width:348px;background:#fff;border-radius:6px;box-shadow:0 2px 8px rgba(31,35,40,.08);padding:14px;overflow-y:auto;display:flex;flex-direction:column;gap:10px;font-size:12px}\n.pex .sec{border:1px solid #e4e5e0;padding:10px;border-radius:4px;background:#f6f7f4}\n.pex .sec h3{font-size:12px;font-weight:600;color:#3f464c;margin-bottom:8px;text-transform:uppercase;letter-spacing:.4px}\n.pex .sg{margin-bottom:9px}\n.pex .sg:last-child{margin-bottom:0}\n.pex .sl{display:flex;flex-wrap:nowrap;align-items:baseline;justify-content:space-between;gap:10px;font-size:12px;margin-bottom:4px}\n.pex .sl strong{color:#1f2328;font-weight:400;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n.pex .sl span{color:#6b7178;white-space:nowrap;flex:0 0 auto}\n.pex input[type=range]{display:block;width:100%;height:4px;border-radius:2px;background:#e4e5e0;outline:none;accent-color:#3f464c;cursor:pointer}\n.pex select{width:100%;padding:5px 6px;font-size:12px;border:1px solid #d7d9d3;border-radius:3px;background:#fff;color:#1f2328;cursor:pointer;margin-bottom:7px}\n.pex .fi{display:flex;align-items:center;gap:7px;margin-bottom:5px;font-size:12px}\n.pex .fi:last-child{margin-bottom:0}\n.pex .fi input{accent-color:#3f464c;cursor:pointer;width:13px;height:13px;flex-shrink:0}\n.pex .fi label{cursor:pointer;user-select:none;display:flex;align-items:center;gap:6px;flex:1;min-width:0}\n.pex .dot{width:10px;height:10px;border-radius:50%;flex-shrink:0;display:inline-block}\n.pex .num{width:18px;height:18px;border-radius:50%;flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;font-size:11px;font-weight:700;color:#fff}\n.pex .cnt{color:#6b7178;font-size:12px;margin-left:auto;flex-shrink:0}\n.pex .ell{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n.pex button.act{width:100%;padding:8px;background:#3f464c;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:12px;font-weight:600}\n.pex button.act:hover{background:#2b3136}\n.pex .mini{display:flex;gap:6px}\n.pex button.tiny{flex:1;padding:7px 5px;min-height:28px;background:#fff;color:#3f464c;border:1px solid #d7d9d3;border-radius:3px;cursor:pointer;font-size:12px}\n.pex button.tiny:hover{background:#eceee9}\n.pex #pex-tip{position:absolute;pointer-events:none;background:#1f2328;color:#fff;padding:7px 10px;border-radius:4px;font-size:12px;line-height:1.45;max-width:330px;display:none;z-index:20;box-shadow:0 4px 14px rgba(0,0,0,.25)}\n.pex #pex-tip .t{font-weight:600;margin-bottom:2px}\n.pex #pex-tip .m{color:#b9bfc5;font-size:12px}\n.pex #pex-note{position:absolute;left:12px;top:9px;font-size:12px;color:#6b7178;background:rgba(255,255,255,.9);padding:4px 8px;border-radius:3px;max-width:62%}\n.pex #pex-modal{display:none;position:fixed;inset:0;background:rgba(31,35,40,.45);z-index:1000;align-items:center;justify-content:center}\n.pex #pex-modal.on{display:flex}\n.pex #pex-mc{background:#fff;border-radius:8px;max-width:620px;width:90%;max-height:84vh;overflow-y:auto;padding:24px;box-shadow:0 12px 44px rgba(0,0,0,.3);position:relative}\n.pex #pex-mx{position:absolute;top:12px;right:12px;background:none;border:none;font-size:22px;color:#6b7178;cursor:pointer;line-height:1}\n.pex #pex-mx:hover{color:#1f2328}\n.pex .mt{font-size:18px;font-weight:600;margin-bottom:3px;padding-right:34px}\n.pex .mid{font-size:12px;color:#8a9097}\n.pex .mhead{border-bottom:1px solid #e4e5e0;padding-bottom:14px;margin-bottom:14px}\n.pex .ms{margin-bottom:14px;padding-bottom:14px;border-bottom:1px solid #e4e5e0}\n.pex .ms:last-child{border-bottom:none;margin-bottom:0;padding-bottom:0}\n.pex .ms h4{font-size:12px;font-weight:600;color:#6b7178;margin-bottom:7px;text-transform:uppercase;letter-spacing:.6px}\n.pex .kv{display:grid;grid-template-columns:158px 1fr;gap:5px 12px;font-size:12px;line-height:1.5}\n.pex .kv .k{color:#6b7178}\n.pex .tag{display:inline-block;background:#f6f7f4;border:1px solid #e4e5e0;padding:3px 7px;border-radius:3px;margin:0 4px 4px 0;font-size:12px;text-decoration:none;color:#3f464c}\n.pex .tag:hover{background:#eceee9}\n.pex .badge{display:inline-block;padding:3px 9px;border-radius:3px;font-size:12px;font-weight:600;border:1px solid}\n.pex .mlink{display:inline-block;margin-top:11px;padding:8px 13px;background:#3f464c;color:#fff;text-decoration:none;border-radius:4px;font-size:12px;font-weight:600}\n.pex .mlink:hover{background:#2b3136}\n.pex .bar{height:7px;background:#eceee9;border-radius:4px;overflow:hidden;margin-top:3px}\n.pex .bar i{display:block;height:100%}\n.pex .fl{display:flex;align-items:center;gap:8px;font-size:12px;padding:3px 0}\n.pex .fl .ck{width:15px;height:15px;border-radius:3px;display:inline-flex;align-items:center;justify-content:center;font-size:10px;font-weight:700;color:#fff;flex-shrink:0}\n.pex .fsum{font-size:12px;color:#6b7178;margin-bottom:8px}\n.pex::-webkit-scrollbar{width:7px}\n.pex::-webkit-scrollbar-thumb{background:#c9ccc6;border-radius:4px}\n.pex .brand{color:#1f2328;line-height:0;flex-shrink:0}\n.pex .brand svg{overflow:visible}\n.pex .fi{display:grid;grid-template-columns:13px 1fr 26px;align-items:center;gap:7px}\n.pex .fi label{min-width:0}\n.pex button.eye{background:none;border:none;padding:4px 0;min-height:24px;min-width:24px;cursor:pointer;color:#6b7178;line-height:0;\n  display:flex;align-items:center;justify-content:center}\n.pex button.eye:hover{color:#3f464c}\n.pex button.eye.off{color:#c9ccc6}\n.pex .fi2{display:flex;align-items:center;gap:7px;font-size:12px}\n.pex .fi2 input{accent-color:#3f464c;cursor:pointer;width:13px;height:13px}\n.pex .fi2 label{cursor:pointer;user-select:none}\n.pex .hint{font-size:12px;color:#6b7178;margin-top:6px;line-height:1.4}\n.pex .pex #pex-legend, .pex .pex #pex-edgeLegend{max-height:208px;overflow-y:auto;margin-top:2px;padding-right:2px}\n.pex #pex-legend, .pex #pex-edgeLegend{max-height:208px;overflow-y:auto;margin-top:2px;padding-right:2px}\n.pex .sec h3{position:sticky;top:0;background:#f6f7f4;z-index:1}\n.pex .searchwrap{position:relative}\n.pex #pex-q{width:100%;padding:7px 10px;font-size:12px;font-family:inherit;color:#1f2328;\n  border:1px solid #d7d9d3;border-radius:5px;background:#fff;outline:none}\n.pex #pex-q:focus{border-color:#9aa0a6;box-shadow:0 0 0 3px rgba(63,70,76,.08)}\n.pex #pex-sugg{display:none;position:fixed;overflow-y:auto;\n  background:#fff;border:1px solid #d7d9d3;border-radius:6px;box-shadow:0 8px 24px rgba(31,35,40,.16);z-index:400}\n.pex #pex-sugg.on{display:block}\n.pex .sgrow{padding:7px 10px;cursor:pointer;border-bottom:1px solid #f2f3f0;display:flex;gap:8px;align-items:baseline}\n.pex .sgrow:last-child{border-bottom:none}\n.pex .sgrow:hover, .pex .sgrow.sel{background:#f6f7f4}\n.pex .sgrow .kind{font-size:12px;text-transform:uppercase;letter-spacing:.6px;color:#fff;\n  background:#9aa0a6;border-radius:3px;padding:2px 5px;flex:none;min-width:34px;text-align:center}\n.pex .sgrow .kind.aop{background:#3f464c}\n.pex .sgrow .kind.ke{background:#8cba6e}\n.pex .sgrow .kind.ker{background:#7fa8c9}\n.pex .sgrow .t{font-size:12px;color:#1f2328;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n.pex .sgrow .s{font-size:12px;color:#6b7178;flex:none}\n.pex .sgrow .none{color:#6b7178;font-size:12px}\n.pex .fchip{display:flex;align-items:center;gap:7px;font-size:12px;background:#eef1ec;border:1px solid #d7d9d3;\n  border-radius:12px;padding:3px 5px 3px 9px;color:#3f464c;max-width:420px}\n.pex .fchip b{font-weight:600}\n.pex .fchip .x{background:none;border:none;cursor:pointer;color:#6b7178;font-size:14px;line-height:1;padding:0 4px}\n.pex .fchip .x:hover{color:#1f2328}\n.pex #pex-zoomctl{position:absolute;top:12px;right:12px;z-index:40;display:flex;flex-direction:column;gap:5px;\n  opacity:.34;transition:opacity .16s ease}\n.pex #pex-zoomctl:hover, .pex #pex-zoomctl:focus-within{opacity:1}\n.pex #pex-zoomctl button{width:30px;height:30px;display:flex;align-items:center;justify-content:center;\n  background:rgba(255,255,255,.92);color:#3f464c;border:1px solid #d7d9d3;border-radius:5px;\n  cursor:pointer;padding:0;box-shadow:0 1px 3px rgba(31,35,40,.12)}\n.pex #pex-zoomctl button:hover{background:#fff;border-color:#9aa0a6;color:#1f2328}\n.pex #pex-zoomctl button:active{background:#f0f1ee}\n.pex{display:flex;flex-direction:column;flex:1;min-height:0;min-width:0;overflow:hidden}\n.pex #pex-main{min-height:0;min-width:0}\n.pex #pex-stage{min-height:0;min-width:0}\n.pex #pex-side{flex:none;min-height:0}\n.pex #pex-grip{flex:none;width:7px;margin:0 -2px;cursor:col-resize;border-radius:4px;background:transparent;\n  position:relative;z-index:30}\n.pex #pex-grip::after{content:'';position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);\n  width:3px;height:40px;border-radius:2px;background:#d7d9d3}\n.pex #pex-grip:hover::after, .pex #pex-grip.on::after{background:#9aa0a6;height:64px}\nbody.resizing{cursor:col-resize;user-select:none}\n.pex #pex-chip{display:flex;flex-wrap:wrap;gap:6px;align-items:center}\n.pex .clearall{font-size:12px;padding:3px 9px;background:#fff;color:#3f464c;border:1px solid #d7d9d3;\n  border-radius:12px;cursor:pointer;font-family:inherit}\n.pex .clearall:hover{background:#f0f1ee;border-color:#9aa0a6;color:#1f2328}\n.pex #pex-dataview{display:none;position:absolute;inset:0;overflow-y:auto;padding:14px 16px 24px;background:#fff}\n.pex #pex-dataview.on{display:block}\n.pex .dsec{font-size:12px;font-weight:700;color:#3f464c;text-transform:uppercase;letter-spacing:.5px;\n  margin:4px 0 10px}\n.pex .drow{margin-bottom:26px}\n.pex .dpanel{border:1px solid #e4e5e0;border-radius:6px;background:#fff;padding:10px 12px 4px;margin-bottom:14px}\n.pex .dpanel svg{width:100%;height:auto;display:block}\n.pex .dhead{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:10px;margin-bottom:4px}\n.pex .dhead h4{font-size:13px;font-weight:700;color:#1f2328}\n.pex .dleg{display:flex;flex-wrap:wrap;gap:12px;font-size:12px;color:#6b7178}\n.pex .dlg{display:flex;align-items:center;gap:5px}\n.pex .dlg i{width:9px;height:9px;border-radius:2px;display:inline-block}\n.pex .dlg b{color:#3f464c;font-weight:600}\n.pex .dempty{color:#6b7178;font-size:12px;padding:30px;text-align:center}\n.pex .hint{font-size:12px;color:#6b7178;margin-top:7px;line-height:1.45}\n.pex #pex-dcard{display:none;position:fixed;z-index:500;width:330px;background:#fff;border:1px solid #d7d9d3;\n  border-radius:7px;box-shadow:0 10px 30px rgba(31,35,40,.18);padding:12px 14px;pointer-events:none}\n.pex #pex-dcard.on{display:block}\n.pex .dcard-h{display:flex;align-items:center;gap:8px;font-size:12.5px;color:#1f2328}\n.pex .dcard-h i{width:10px;height:10px;border-radius:2px;flex:none}\n.pex .dcard-h b{font-weight:700}\n.pex .dcard-n{font-size:12px;color:#3f464c;font-weight:600;margin:3px 0 7px}\n.pex .dcard-n span{color:#6b7178;font-weight:400}\n.pex #pex-dcard p{font-size:12px;line-height:1.5;color:#3f464c;margin:0}\n.pex #pex-dcard p.why{margin-top:8px;padding-top:8px;border-top:1px dashed #d7d9d3;color:#6b7178}\n.pex svg.dim .dseg, .pex svg.dim .bseg{opacity:.34}\n.pex svg.dim .dseg.lift, .pex svg.dim .bseg.lift{opacity:1}\n.pex .dseg, .pex .bseg{transition:opacity .12s ease,transform .12s ease}\n.pex .dseg.lift{filter:drop-shadow(0 2px 5px rgba(31,35,40,.22))}\n.pex .bseg.lift{stroke:#1f2328;stroke-width:1}\n.pex .ddonuts{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:14px;align-items:start}\n.pex .ddonuts .dpanel{margin-bottom:0}\n.pex .dcols{display:grid;gap:14px;align-items:start;grid-template-columns:repeat(auto-fit,minmax(480px,1fr))}\n.pex .dcol{min-width:0;display:flex;flex-direction:column;gap:14px}\n.pex .dcol .dpanel{margin-bottom:0}\n.pex .subh{font-size:12px;font-weight:700;color:#6b7178;text-transform:uppercase;letter-spacing:.5px;margin:8px 0 4px}\n.pex .subh:first-child{margin-top:0}\n.pex .dfull{margin-top:14px}\n.pex .dfull .dpanel{margin-bottom:0}\n.pex .pnav{display:flex;align-items:center;gap:22px;font-size:13px;margin-right:4px}\n.pex .pnav a.signin{display:inline-flex;align-items:center;padding:7px 14px;border-radius:7px;background:#3f464c;color:#fff;font-weight:600;font-size:12.5px}\n.pex .pnav a.signin:hover{background:#2b3136;color:#fff}\n.pex .pnav a{color:#4b5157;text-decoration:none;padding:6px 0}\n.pex .pnav a:hover{color:#1f2328}\n.pex .pnav .on{color:#1f2328;font-weight:600;border-bottom:2px solid #3f464c;padding:6px 0}\n.pex a.brandlink{display:flex;align-items:center;gap:10px;text-decoration:none;color:#1f2328}\n.pex a.brandlink h1{font-size:18px;letter-spacing:-.2px}\n@media (max-width:900px){.pex .pnav a{display:none}.pex .pnav a.signin{display:inline-flex}}\n.pex #pex-playTour{display:inline-flex;align-items:center;gap:6px;border:1px solid #cfd4cd;background:#fff;color:#1f2328;font:600 12.5px/1 inherit;padding:7px 12px;border-radius:7px;cursor:pointer}\n.pex #pex-playTour:hover{background:#f3f5f2;border-color:#9aa49a}\n.pex #pex-playTour .tri{font-size:10px}\n.pex #pex-scrim{position:fixed;inset:0;background:rgba(24,27,31,.66);opacity:0;pointer-events:none;transition:opacity .4s ease;z-index:900}\n.pex.tour-on #pex-scrim{opacity:1;pointer-events:auto}\n.pex.tour-on #pex-stage{position:relative;z-index:950;border-radius:10px;box-shadow:0 0 0 1px rgba(255,255,255,.22),0 26px 90px rgba(0,0,0,.5)}\n.pex.tour-on #pex-modal{background:transparent}\n.pex.tour-on #pex-modal.tourpos{justify-content:flex-start;padding-left:3.5vw}\n.pex.tour-on #pex-modal.tourpos #pex-mc{max-height:76vh;max-width:min(560px,46vw)}\n.pex #pex-story{position:fixed;right:26px;bottom:26px;width:384px;max-width:calc(100vw - 52px);background:#fff;border-radius:12px;z-index:1200;display:none;overflow:hidden;box-shadow:0 30px 90px rgba(0,0,0,.42),0 0 0 1px rgba(31,35,40,.1)}\n.pex #pex-story.on{display:block}\n.pex #pex-story .shead{display:flex;align-items:center;justify-content:space-between;padding:11px 15px 0}\n.pex #pex-story .sn{font:600 12px/1 inherit;letter-spacing:.09em;text-transform:uppercase;color:#7d857c}\n.pex #pex-story .sx{border:0;background:none;color:#7d857c;font:600 12px/1 inherit;cursor:pointer;padding:3px}\n.pex #pex-story .sx:hover{color:#1f2328}\n.pex #pex-story .skick{padding:8px 15px 0;font:600 12px/1.35 inherit;color:#4f8a3d}\n.pex #pex-story .sfig{padding:9px 15px 0;font:700 25px/1.1 inherit;color:#1f2328;letter-spacing:-.015em}\n.pex #pex-story h4{margin:7px 15px 0;font:700 15.5px/1.3 inherit;color:#1f2328}\n.pex #pex-story p{margin:7px 15px 0;font:400 13.3px/1.58 inherit;color:#3f464c}\n.pex #pex-story p.sclose{margin-top:9px;padding-top:9px;border-top:1px solid #eceee9;font-style:italic;color:#1f2328}\n.pex #pex-story .sfoot{display:flex;gap:8px;align-items:center;padding:13px 15px 14px}\n.pex #pex-story .sfoot button{border:1px solid #cfd4cd;background:#fff;color:#1f2328;font:600 12px/1 inherit;padding:7px 11px;border-radius:7px;cursor:pointer}\n.pex #pex-story .sfoot button:hover{background:#f3f5f2}\n.pex #pex-story .sfoot button[disabled]{opacity:.4;cursor:default}\n.pex #pex-story .sfoot .srestart{margin-left:auto}\n.pex #pex-story .sfoot .snext{background:#1f2328;border-color:#1f2328;color:#fff}\n.pex #pex-story .sfoot .snext:hover{background:#000}\n.pex #pex-story .sbar{height:3px;background:#eceee9}\n.pex #pex-story .sbar i{display:block;height:3px;width:0;background:#4f8a3d}\n.pex #pex-helpCard{position:absolute;display:none;z-index:970;background:#fff;border:1px solid #8cba6e;border-radius:9px;padding:9px 13px;font:600 12.5px/1.2 inherit;color:#1f2328;pointer-events:none;box-shadow:0 12px 34px rgba(0,0,0,.24),0 0 0 1px rgba(31,35,40,.1)}\n.pex #pex-helpCard i{position:absolute;right:18px;bottom:-6px;width:12px;height:12px;background:#fff;transform:rotate(45deg);box-shadow:3px 3px 7px rgba(0,0,0,.07)}\n@media (prefers-reduced-motion:reduce){.pex #pex-story .sbar i{transition:none!important}}\n\n/* EXV-01 narrow viewport. The panel is a fixed-width flex item beside the stage, so at phone width the stage was left with 0px and the graph and every chart vanished. Below 900px the panel goes UNDER the stage (the stage keeps a real height of its own, so it measures itself instead of taking what is left), the resize grip is hidden because there is nothing beside it to drag against, and #pex-main scrolls instead of the panel. The inline width that setPanel() writes is overridden with !important for the same reason. */\n@media (max-width:900px){\n.pex #pex-main{flex-direction:column;overflow-y:auto;overflow-x:hidden;flex:1 1 auto}\n.pex #pex-stage{flex:none;width:100%;height:min(64vh,560px);min-height:320px}\n.pex #pex-side{flex:none;width:100%!important;overflow:visible}\n.pex #pex-grip{display:none}\n.pex #pex-header{padding:8px 12px}\n.pex .hgroup{flex-wrap:wrap;gap:8px 14px}\n.pex .hstats{flex-wrap:wrap;gap:4px 14px}\n.pex .hctl{flex-wrap:wrap;gap:8px 13px}\n.pex #pex-note{max-width:calc(100% - 70px)}\n}\n@media (max-width:600px){.pex .sub{display:none}}\n/* EXV-02 / EXV-06: the donut and bar SVGs are drawn in a fixed viewBox, so their type scales with the rendered width. Below the width at which the smallest label is 12px the panel scrolls sideways instead of shrinking the type. */\n.pex .dcol .dpanel{overflow-x:auto}\n.pex .dcol .dpanel svg{min-width:470px;max-width:640px;margin:0 auto}\n.pex .dfull .dpanel{overflow-x:auto}\n.pex .dfull .dpanel svg{min-width:760px}\n/* VZ-13: AOP-Wiki's own ratings are not Ponder results. */\n.pex .wikinote{margin:6px 0 0;padding:6px 8px;border:1px solid #2f5f8f;border-radius:6px;background:#eef3f8;color:#3f464c;font-size:12px;line-height:1.4}\n.pex .wikinote b{color:#1f2328}\n.pex .hatchsw{background:repeating-linear-gradient(45deg,#c9ccc6 0 2px,#fff 2px 4px)}";

const MARKUP = "\n<div id=\"pex-header\">\n  <div class=\"hgroup\">\n    <a class=\"brandlink\" href=\"__HOME__\"><svg class=\"pmark\" viewBox=\"0 0 100 100\" width=\"30\" height=\"30\" role=\"img\" aria-label=\"Ponder\"><g transform=\"rotate(-25 50 50)\" fill=\"none\" stroke=\"currentColor\" stroke-linecap=\"round\"><path d=\"M40.0,50 A12.5,12.5 0 0 1 15.0,50 A12.5,12.5 0 0 1 40.0,50 L58.0,50 A14.0,14.0 0 0 1 86.0,50 A14.0,14.0 0 0 1 58.0,50\" stroke-width=\"7\"/><circle cx=\"27.5\" cy=\"50\" r=\"12.5\" fill=\"currentColor\" stroke=\"none\"/><circle cx=\"72\" cy=\"50\" r=\"14\" fill=\"currentColor\" stroke=\"none\"/></g></svg><h1>Ponder&rsquo;s AOP-Wiki Explorer</h1></a>\n    <div><div class=\"sub\" id=\"pex-subtitle\">Release 2026-10-01</div></div>\n    <div class=\"hstats\">\n      <div><strong id=\"pex-s1\">&mdash;</strong>key events</div>\n      <div><strong id=\"pex-s2\">&mdash;</strong>relationships</div>\n      <div><strong id=\"pex-s3\">&mdash;</strong>AOPs</div>\n      <div><strong id=\"pex-s4\">&mdash;</strong>shown</div>\n    </div>\n  </div>\n  <div class=\"hctl\">\n<nav class=\"pnav\"><a href=\"__HOME__\">About</a><span class=\"on\">Explorer</span><a href=\"mailto:__CONTACT__\">Contact</a><a class=\"signin\" href=\"__SIGNIN__\">__SIGNLABEL__</a></nav>\n    <button id=\"pex-playTour\" title=\"Play the guided tour\"><span class=\"tri\">&#9654;</span>Tour</button>\n    <div class=\"seg\" id=\"pex-vizSeg\"><button data-viz=\"network\" class=\"active\">Network</button><button data-viz=\"data\">Data</button></div>\n    <div id=\"pex-entityWrap\"><span class=\"lbl\">show</span>\n      <div class=\"seg sm\" id=\"pex-entSeg\"><button data-ent=\"aop\">AOPs</button><button data-ent=\"ke\" class=\"active\">Key events</button><button data-ent=\"ker\">Relationships</button></div>\n    </div>\n  </div>\n</div>\n<div id=\"pex-main\">\n  <div id=\"pex-stage\"><canvas id=\"pex-cv\"></canvas><div id=\"pex-dataview\"></div><div id=\"pex-zoomctl\"><button id=\"pex-zIn\" title=\"Zoom in\" aria-label=\"Zoom in\"><svg viewBox=\"0 0 16 16\" width=\"15\" height=\"15\"><path d=\"M8 3.5v9M3.5 8h9\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linecap=\"round\" fill=\"none\"/></svg></button><button id=\"pex-zOut\" title=\"Zoom out\" aria-label=\"Zoom out\"><svg viewBox=\"0 0 16 16\" width=\"15\" height=\"15\"><path d=\"M3.5 8h9\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linecap=\"round\" fill=\"none\"/></svg></button><button id=\"pex-zFit\" title=\"Centre the network\" aria-label=\"Centre the network\"><svg viewBox=\"0 0 16 16\" width=\"15\" height=\"15\"><circle cx=\"8\" cy=\"8\" r=\"3\" stroke=\"currentColor\" stroke-width=\"1.5\" fill=\"none\"/><path d=\"M8 1v2.2M8 12.8V15M1 8h2.2M12.8 8H15\" stroke=\"currentColor\" stroke-width=\"1.5\" stroke-linecap=\"round\"/></svg></button></div><div id=\"pex-tip\"></div><div id=\"pex-note\"></div></div>\n  <div id=\"pex-grip\" title=\"Drag to resize; double-click to reset\"></div>\n  <div id=\"pex-side\">\n    <div class=\"sec\" id=\"pex-searchSec\"><h3>Find</h3>\n      <div class=\"searchwrap\">\n        <input id=\"pex-q\" type=\"search\" autocomplete=\"off\" spellcheck=\"false\"\n               placeholder=\"AOP, key event or relationship&hellip;\" aria-label=\"Search\">\n        <div id=\"pex-sugg\"></div>\n      </div>\n      <div id=\"pex-chip\" style=\"display:none;margin-top:8px\"></div>\n    </div>\n    <div class=\"sec\" id=\"pex-dataSec\" style=\"display:none\"><h3>Data panels</h3>\n      <div class=\"seg sm\" id=\"pex-dataMode\" style=\"margin-bottom:8px\"><button data-dm=\"count\" class=\"active\">Counts</button><button data-dm=\"pct\">Share</button></div>\n      <div class=\"subh\">Current release &mdash; donuts</div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-dpDaop\" checked><label for=\"pex-dpDaop\">AOP assessment level</label></div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-dpDke\" checked><label for=\"pex-dpDke\">Key event description level</label></div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-dpDker\" checked><label for=\"pex-dpDker\">Relationship level</label></div>\n      <div class=\"subh\">Every release &mdash; stacked bars</div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-dpStatus\" checked><label for=\"pex-dpStatus\">AOP status</label></div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-dpAlevel\" checked><label for=\"pex-dpAlevel\">AOP assessment level</label></div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-dpKlevel\" checked><label for=\"pex-dpKlevel\">Relationship level</label></div>\n      <div class=\"hint\">Donuts read AOP, KE, KER; each bar chart spans the full width beneath them. Stacks run from the least-advanced category at the base.</div>\n    </div>\n    <div class=\"sec\" id=\"pex-axisSec\" style=\"display:none\">\n      <h3>Axes</h3>\n      <div class=\"sl\"><strong>X axis</strong></div><select id=\"pex-selX\"></select>\n      <div class=\"sl\"><strong>Y axis</strong></div><select id=\"pex-selY\"></select>\n      <div class=\"sg\"><div class=\"sl\"><strong>Jitter</strong><span id=\"pex-vJit\">0.45</span></div>\n        <input type=\"range\" id=\"pex-rJit\" min=\"0\" max=\"1\" step=\"0.05\" value=\"0.45\"></div>\n    </div>\n    <div class=\"sec\" id=\"pex-colourSec\"><h3>Colour nodes by</h3><select id=\"pex-selColour\"></select>\n      <div class=\"mini\"><button class=\"tiny\" id=\"pex-nAll\">All coloured</button><button class=\"tiny\" id=\"pex-nNone\">All grey</button></div>\n      <div class=\"mini\" style=\"margin-top:5px\"><button class=\"tiny\" id=\"pex-nShow\">Show all</button><button class=\"tiny\" id=\"pex-nHide\">Hide all</button></div>\n      <div id=\"pex-legend\"></div></div>\n    <div class=\"sec\" id=\"pex-edgeColourSec\"><h3>Colour relationships by</h3><select id=\"pex-selEdgeColour\"></select>\n      <div class=\"mini\" id=\"pex-edgeAllNone\" style=\"display:none\"><button class=\"tiny\" id=\"pex-eAll\">All coloured</button><button class=\"tiny\" id=\"pex-eNone\">All grey</button></div>\n      <div class=\"mini\" id=\"pex-edgeShowHide\" style=\"display:none;margin-top:5px\"><button class=\"tiny\" id=\"pex-eShow\">Show all</button><button class=\"tiny\" id=\"pex-eHide\">Hide all</button></div>\n      <div class=\"fi\" id=\"pex-rowGroup\" style=\"display:none\"><input type=\"checkbox\" id=\"pex-cGroup\"><label for=\"pex-cGroup\">Reorganise network into these clusters</label></div>\n      <div id=\"pex-edgeLegend\"></div></div>\n    <div class=\"sec\" id=\"pex-appearSec\">\n      <h3 id=\"pex-apTitle\">Appearance</h3>\n      <div class=\"sg\"><div class=\"sl\"><strong>Node size</strong><span id=\"pex-vSize\">1.0&times;</span></div>\n        <input type=\"range\" id=\"pex-rSize\" min=\"0.2\" max=\"10\" step=\"0.05\" value=\"1\"></div>\n      <div class=\"sg\"><div class=\"sl\"><strong>Node spacing</strong><span id=\"pex-vSpace\">1.00&times;</span></div>\n        <input type=\"range\" id=\"pex-rSpace\" min=\"0.2\" max=\"4\" step=\"0.02\" value=\"1\"></div>\n      <div class=\"sg\" id=\"pex-rowSpread\" style=\"display:none\"><div class=\"sl\"><strong>Cluster separation</strong><span id=\"pex-vSpread2\">1.00&times;</span></div>\n        <input type=\"range\" id=\"pex-rSpread\" min=\"0\" max=\"2.5\" step=\"0.01\" value=\"1\"></div>\n      <div class=\"sg\" id=\"pex-rowGrav\"><div class=\"sl\"><strong>Gravity</strong><span id=\"pex-vGrav\">0.50</span></div>\n        <input type=\"range\" id=\"pex-rGrav\" min=\"0\" max=\"1\" step=\"0.01\" value=\"0.5\"></div>\n      <div class=\"sg\" id=\"pex-rowIso\"><div class=\"sl\"><strong>Unconnected KE distance</strong><span id=\"pex-vIso\">0.90&times;</span></div>\n        <input type=\"range\" id=\"pex-rIso\" min=\"0\" max=\"3\" step=\"0.01\" value=\"0.9\"></div>\n      <div class=\"sg\" id=\"pex-rowEdge\"><div class=\"sl\"><strong>Edge thickness</strong><span id=\"pex-vEdge\">1.0&times;</span></div>\n        <input type=\"range\" id=\"pex-rEdge\" min=\"0.1\" max=\"10\" step=\"0.05\" value=\"1\"></div>\n      <div class=\"sg\" id=\"pex-rowOpac\"><div class=\"sl\"><strong>Edge opacity</strong><span id=\"pex-vOpac\">70%</span></div>\n        <input type=\"range\" id=\"pex-rOpac\" min=\"0\" max=\"100\" step=\"1\" value=\"70\"></div>\n      <div class=\"sg\"><div class=\"sl\"><strong>Node opacity</strong><span id=\"pex-vNodeOpac\">35%</span></div>\n        <input type=\"range\" id=\"pex-rNodeOpac\" min=\"0\" max=\"100\" step=\"1\" value=\"35\"></div>\n      <div class=\"sg\"><div class=\"sl\"><strong>Node outline</strong><span id=\"pex-vStroke\">0.0</span></div>\n        <input type=\"range\" id=\"pex-rStroke\" min=\"0\" max=\"3\" step=\"0.1\" value=\"0\"></div>\n      <div class=\"sg\" id=\"pex-rowMinDeg\"><div class=\"sl\"><strong>Min. relationships</strong><span id=\"pex-vMinDeg\">0</span></div>\n        <input type=\"range\" id=\"pex-rMinDeg\" min=\"0\" max=\"20\" step=\"1\" value=\"0\"></div>\n    </div>\n    <div class=\"sec\" id=\"pex-dispSec2\"><h3>Labels</h3>\n      <div class=\"fi2\"><input type=\"checkbox\" id=\"pex-cLabel\" checked><label for=\"pex-cLabel\">Number and name the clusters</label></div>\n      <div class=\"sg\" style=\"margin-top:9px\"><div class=\"sl\"><strong>Label opacity</strong><span id=\"pex-vLabelOpac\">100%</span></div>\n        <input type=\"range\" id=\"pex-rLabelOpac\" min=\"5\" max=\"100\" step=\"1\" value=\"100\"></div>\n      <div class=\"hint\" id=\"pex-labelHint\">Numbers mark each group's centre; the legend lists them.</div>\n    </div>\n    <div class=\"sec\" id=\"pex-dispSec\"><h3>Display</h3>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-cEdges\" checked><label for=\"pex-cEdges\">Show relationships</label></div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-cIso\" checked><label for=\"pex-cIso\">Unconnected key events<span class=\"cnt\" id=\"pex-isoCount\">&mdash;</span></label></div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-cArrow\"><label for=\"pex-cArrow\">Direction arrows (zoom in)</label></div>\n    </div>\n    <div class=\"sec\" id=\"pex-resetSec\"><button class=\"act\" id=\"pex-bReset\">Reset view</button></div>\n  </div>\n</div>\n<div id=\"pex-dcard\"></div>\n<div id=\"pex-scrim\"></div>\n<div id=\"pex-story\"><div class=\"shead\"><span class=\"sn\"></span><button class=\"sx\" type=\"button\">Exit tour</button></div><div class=\"skick\"></div><div class=\"sfig\"></div><h4></h4><p class=\"sbody\"></p><p class=\"sclose\" hidden></p><div class=\"sfoot\"><button class=\"sprev\" type=\"button\">Back</button><button class=\"splay\" type=\"button\">Pause</button><button class=\"srestart\" type=\"button\">Restart</button><button class=\"snext\" type=\"button\">Next</button></div><div class=\"sbar\"><i></i></div></div>\n<div id=\"pex-modal\"><div id=\"pex-mc\"><button id=\"pex-mx\">&times;</button><div id=\"pex-mb\"></div></div></div>\n"

export function mountExplorer(root, DATA, opts = {}) {
  root.innerHTML = MARKUP
    .split('__HOME__').join(opts.homeHref || '#/landing')
    .split('__CONTACT__').join(opts.contactEmail || '')
    .split('__SIGNIN__').join(opts.signInHref || '#/landing')
    .split('__SIGNLABEL__').join(opts.signInLabel || 'Sign in')
  const byId = (id) => root.querySelector('#pex-' + id)
  const qsa = (sel) => Array.from(root.querySelectorAll(sel))
  const bound = []
  const cleanups = []
  const on = (target, type, fn, opts2) => { target.addEventListener(type, fn, opts2); bound.push([target, type, fn, opts2]) }

const C={MIE:'#8cba6e',KE:'#f0cf6a',AO:'#eebcaa',GREY:'#3f464c'};
const NEUTRAL='#b4b8bc';
/* VZ-13. These are AOP-Wiki's OWN ratings of a relationship, as its authors
   declared them; Ponder has not assessed anything here. They used to be drawn
   in the green / yellow / salmon that Ponder uses for its own High / Moderate /
   Low, so a wiki value read as a Ponder result. They now take a blue ramp that
   Ponder uses nowhere else (the donuts are green-yellow-salmon, the release bars
   violet), dark to light as the rating falls, so it also survives greyscale.
   'Not Specified' is the neutral grey, as it is in the AOP workspace graph
   (EXV-07): an absence is not a rung of the ramp. */
const RATING={High:'#2f5f8f',Moderate:'#6f9cc4',Low:'#bcd3e8','Not Specified':'#c9ccc6'};
const WIKI_NOTE='<div class="wikinote"><b>As declared on AOP-Wiki.</b> These ratings are the wiki authors&rsquo; own, not a Ponder assessment.</div>';
const LEVELC={Molecular:'#8cba6e',Cellular:'#b4c98f',Tissue:'#f0cf6a',Organ:'#e8b89a',Individual:'#eebcaa',Population:'#3f464c',unknown:'#c9ccc6'};
const SRCC={'organ-level AO':'#8cba6e','organ-level AO + AOP context':'#a8c98a',
  'AOP context':'#f0cf6a','AO text':'#e8b89a','constituent KEs':'#eebcaa',
  unanimous:'#8cba6e',majority:'#f0cf6a','split across AOPs':'#eebcaa',unclassified:'#7fa8c9'};
/* NV-06. The OECD status of an AOP is an ordinal, and it was drawn in the
   donut palette - the same green that means "fully assessed" one panel away.
   It now reads from the one status-to-token map, so the canvas and the status
   bars cannot say different things about the same AOP. */
const STATUSC=STATUS_BAR;
const DIRC={ascending:'#8cba6e','same level':'#f0cf6a',descending:'#eebcaa','level unknown':'#c9ccc6'};
const ADJC={adjacent:'#8cba6e','non-adjacent':'#eebcaa',unknown:'#c9ccc6'};
const FIELDC={all:'#8cba6e',most:'#b4c98f',some:'#f0cf6a',few:'#eebcaa',none:'#c9ccc6'};
const EPC={};
(function(){const pal=['#8cba6e','#f0cf6a','#eebcaa','#7fa8c9','#c9a0c7','#9ec6b8','#d9b48f','#a8b86e','#cf8f8f','#8fa5b5','#b9a6cf','#6b9e86','#d6c08a','#b58fa8','#86b5b5','#c2a37a','#9aa0a6'];
 DATA.meta.endpoints.forEach((e,i)=>EPC[e]=e==='Unclassified'?'#c9ccc6':pal[i%pal.length]);})();

const EYE_ON='<svg viewBox="0 0 20 14" width="15" height="12" aria-hidden="true"><path d="M1 7s3.2-5.4 9-5.4S19 7 19 7s-3.2 5.4-9 5.4S1 7 1 7z" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="10" cy="7" r="2.3" fill="currentColor"/></svg>';
const EYE_OFF='<svg viewBox="0 0 20 14" width="15" height="12" aria-hidden="true"><path d="M1 7s3.2-5.4 9-5.4S19 7 19 7s-3.2 5.4-9 5.4S1 7 1 7z" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M3 12.6L17 1.4" stroke="currentColor" stroke-width="1.5"/></svg>';
const cv=byId('cv'),ctx=cv.getContext('2d',{alpha:false}),
      stage=byId('stage'),tip=byId('tip');
const keById={},aopById={};DATA.ke.forEach(k=>keById[k.id]=k);DATA.aop.forEach(a=>aopById[a.id]=a);
const PAD={l:52,r:16,t:14,b:76};
/* The Y tick labels are category names like 'Developmental neurotoxicity', which
   neither fit 52 px nor survive truncation, so the left reserve is measured from
   the longest label actually on the axis before any coordinate is computed. */
function fitYPad(){
  if(viz!=='cluster'||!scaleY){PAD.l=52;return;}
  ctx.font='10px -apple-system,sans-serif';
  let w=0;
  const labs=scaleY.cat?scaleY.cats.map(String)
    :(()=>{const o=[],n=6,st=(scaleY.max-scaleY.min)/n;
       for(let i=0;i<=n;i++){const v=scaleY.min+st*i;
         o.push(Math.abs(v)>=100?v.toFixed(0):(Math.abs(v)>=1?v.toFixed(1):v.toFixed(2)));}
       return o;})();
  labs.forEach(s=>{w=Math.max(w,ctx.measureText(String(s).slice(0,34)).width);});
  PAD.l=Math.min(250,Math.max(52,Math.ceil(w)+24));
}

let viz='network',ent='ke';
let size=1,space=1,edgeW=1,edgeO=.7,nodeO=.35,isoSpread=.9,stroke=0,minDeg=0,jit=.45;
let showEdges=true,showIso=true,showArrow=false,labelClusters=true,groupLayout=false,satGrav=0.5,clusterSpread=1.0,labelO=1;
let zoom=1,panX=0,panY=0,drag=false,moved=0,lx=0,ly=0,hover=null,hoverEdge=null;
let storyHL=null;const STORY_DIM=.10;let storyLit=null;
const LITC={full:'#8cba6e',partly:'#f0cf6a',none:'#eebcaa'};
const KLEV={};DATA.ker.forEach(function(e){var t=(e.bp>0?1:0)+(e.em>0?1:0)+(e.qu>0?1:0);
  KLEV[e.id]=(t===3&&e.w!=='Not Specified'&&e.q!=='Not Specified')?'full':((e.nf>0||t>0)?'partly':'none');});
const LIT_A=.95;let sparkle=null,REVEALED=null,isoQ=null;const SPARKC='#8cba6e';
const ISO_MS=170;
/* The key events no relationship can light sparkle on their own, in random
   order, one flash each, and are left in colour. */
function isoA(id){
  if(!isoQ)return 0;
  const w=isoQ.at[id];if(w===undefined)return 0;
  const t=performance.now()-isoQ.t0-w;
  if(t<0)return 0;
  if(t>ISO_MS){REVEALED.add(id);return 0;}
  return Math.sin((t/ISO_MS)*Math.PI);
}
const SPARK={},SPARK_MS=120,SPARK_TICK=22;
const SPARK_AT0=3,SPARK_AT1=6,SPARK_SLOW=2000,SPARK_RAMP=5000;let SPARK_MAX=0;
/* The closing sweep. Relationships are ordered by the distance of their midpoint
   from the centre of the network and fire in small groups, so the green runs
   outwards; a little scatter keeps it from marching. It opens at three at a time
   for the first two seconds, then accelerates to six. Each fires exactly once. */
function buildSpark(){
  const r=[];
  for(let i=0;i<links.length;i++){const A=pts[links[i].a],B=pts[links[i].b];
    if(!A||!B)continue;
    const mx=(A.x+B.x)/2,my=(A.y+B.y)/2;
    r.push([links[i].o.id,Math.sqrt(mx*mx+my*my)]);}
  r.sort(function(a,b){return a[1]-b[1];});
  SPARK_MAX=0;
  let t=0,i=0;
  while(i<r.length){
    const over=Math.max(0,t-SPARK_SLOW)/SPARK_RAMP;
    const g=Math.round(Math.min(SPARK_AT1,SPARK_AT0+(SPARK_AT1-SPARK_AT0)*Math.min(1,over)));
    for(let k=0;k<g&&i<r.length;k++,i++){
      const w=Math.max(0,t+(Math.random()*2-1)*SPARK_TICK*1.5);
      SPARK[r[i][0]]=w;if(w>SPARK_MAX)SPARK_MAX=w;}
    t+=SPARK_TICK;}
}
function sparkA(id){
  const w=SPARK[id];if(w===undefined)return 0;
  const t=performance.now()-sparkle.t0-w;
  if(t<0)return 0;
  if(REVEALED){const e=KERBY[id];if(e){REVEALED.add(e.u);REVEALED.add(e.d);}}
  if(t>SPARK_MS)return 0;
  return Math.sin((t/SPARK_MS)*Math.PI);
}
let off=new Set(),plain=new Set(),pts=[],links=[],colourKey='role',edgeColourKey='none',edgeOn=new Set(),edgeHide=new Set();
let xKey='cx',yKey='cy',scaleX=null,scaleY=null,groups=[],netGroups=[];
/* Which cluster a key event belongs to in a grouped layout: the commonest
   category among its own relationships, ties broken by the legend order - the
   same rule the offline layout used, so this is derived rather than shipped. */
const CATCACHE={};
function nodeCats(attr){
  if(CATCACHE[attr])return CATCACHE[attr];
  const s=EDGE_SCHEMES[attr];if(!s||!s.get)return (CATCACHE[attr]={});
  const rank={};s.order.forEach((c,i)=>rank[c]=i);
  const tally={};
  DATA.ker.forEach(e=>{const c=s.get(e);
    [e.u,e.d].forEach(id=>{(tally[id]=tally[id]||{})[c]=(tally[id][c]||0)+1;});});
  const out={};
  Object.keys(tally).forEach(id=>{
    let best=null,bn=-1,br=1e9;
    Object.keys(tally[id]).forEach(c=>{const n=tally[id][c],r=rank[c]==null?99:rank[c];
      if(n>bn||(n===bn&&r<br)){best=c;bn=n;br=r;}});
    out[id]=best;});
  return (CATCACHE[attr]=out);
}
function layoutKey(){return (groupLayout&&edgeColourKey!=='none'&&DATA.pos[edgeColourKey])?edgeColourKey:'force';}

byId('s1').textContent=DATA.meta.n_ke.toLocaleString();
byId('s2').textContent=DATA.meta.n_ker.toLocaleString();
byId('s3').textContent=DATA.meta.n_aop.toLocaleString();
byId('isoCount').textContent=DATA.meta.n_iso.toLocaleString();
function roleOf(k){return !k.r||!k.r.length?'KE':(k.r.length>1?'MULTI':k.r[0]);}
function kindNow(){return viz==='network'?'ke':ent;}

/* ---------- colour schemes ---------- */
const GREY_SCHEME={label:'No colour \u2014 all grey',get:()=>'all',order:['all'],
  name:{all:'All nodes'},col:()=>NEUTRAL,plain:true};
function fieldsScheme(kind){
  const N=DATA.meta.nfield[kind];
  return {label:'Fields completed (0\u2013'+N+')',
    get:o=>{const n=o.nf;return n>=N?'all':n===0?'none':(n>=Math.ceil(N*2/3)?'most':(n>=Math.ceil(N/3)?'some':'few'));},
    order:['all','most','some','few','none'],
    name:{all:'All '+N+' fields',most:'Most fields',some:'Some fields',few:'A few fields',none:'No fields'},
    col:g=>FIELDC[g]};
}
function nodeSchemes(){
  const base={};
  if(viz==='network'||ent==='ke'){
    base.role={label:'Classification (MIE / KE / AO)',get:k=>roleOf(k),order:['MIE','KE','AO','MULTI'],
      name:{MIE:'Molecular initiating event',KE:'Key event',AO:'Adverse outcome',MULTI:'Multiple roles'},
      col:g=>g==='MULTI'?null:C[g]};
    base.lo={label:'Biological level',get:k=>k.l||'unknown',order:DATA.meta.levels.concat(['unknown']),
      col:g=>LEVELC[g]||C.GREY};
    base.ep={label:'Toxicological endpoint',get:k=>k.ep,order:DATA.meta.endpoints,col:g=>EPC[g]};
    base.es={label:'How endpoint was assigned',get:k=>k.es,order:DATA.cats.es,
      name:{"organ-level AO": "From its organ-level AO", "organ-level AO + AOP context": "Organ-level AO, refined by context", "AOP context": "From the AOP as a whole", "AO text": "From AO text", "constituent KEs": "From its key events", "unanimous": "All its AOPs agree", "majority": "Majority of its AOPs", "split across AOPs": "Split across its AOPs", "unclassified": "Could not classify"},col:g=>SRCC[g]||'#c9ccc6'};
    base.nf=fieldsScheme('ke');
  }else if(ent==='ker'){
    base.role={label:'Weight of evidence (AOP-Wiki)',wiki:true,get:k=>k.w,order:['High','Moderate','Low','Not Specified'],
      name:{'Not Specified':'Not specified'},col:g=>RATING[g]};
    base.q={label:'Quantitative understanding (AOP-Wiki)',wiki:true,get:k=>k.q,order:['High','Moderate','Low','Not Specified'],
      name:{'Not Specified':'Not specified'},col:g=>RATING[g]};
    base.kl={label:'Inferred KER level (downstream KE)',get:k=>k.kl,order:DATA.meta.levels.concat(['unknown']),
      col:g=>LEVELC[g]||C.GREY};
    base.dir={label:'Direction across levels',get:k=>k.dir,order:['ascending','same level','descending','level unknown'],col:g=>DIRC[g]};
    base.j={label:'Adjacency',get:k=>k.j,order:['adjacent','non-adjacent','unknown'],col:g=>ADJC[g]};
    base.ep={label:'Toxicological endpoint',get:k=>k.ep,order:DATA.meta.endpoints,col:g=>EPC[g]};
    base.es={label:'How endpoint was assigned',get:k=>k.es,order:DATA.cats.es,
      name:{"organ-level AO": "From its organ-level AO", "organ-level AO + AOP context": "Organ-level AO, refined by context", "AOP context": "From the AOP as a whole", "AO text": "From AO text", "constituent KEs": "From its key events", "unanimous": "All its AOPs agree", "majority": "Majority of its AOPs", "split across AOPs": "Split across its AOPs", "unclassified": "Could not classify"},col:g=>SRCC[g]||'#c9ccc6'};
    base.nf=fieldsScheme('ker');
  }else{
    base.role={label:'OECD status',get:k=>k.s,order:['WPHA/WNT Endorsed','Under Review','Under Development','Not specified'],col:g=>STATUSC[g]};
    base.ep={label:'Toxicological endpoint',get:k=>k.ep,order:DATA.meta.endpoints,col:g=>EPC[g]};
    base.es={label:'How endpoint was assigned',get:k=>k.es,order:DATA.cats.es,
      name:{"organ-level AO": "From its organ-level AO", "organ-level AO + AOP context": "Organ-level AO, refined by context", "AOP context": "From the AOP as a whole", "AO text": "From AO text", "constituent KEs": "From its key events", "unanimous": "All its AOPs agree", "majority": "Majority of its AOPs", "split across AOPs": "Split across its AOPs", "unclassified": "Could not classify"},col:g=>SRCC[g]||'#c9ccc6'};
    base.nf=fieldsScheme('aop');
  }
  base.none=GREY_SCHEME;
  return base;
}
function nodeScheme(){const s=nodeSchemesFor();return s[colourKey]||s.role;}

const EDGE_SCHEMES={
  none:{label:'Uniform grey',get:null},
  w:{label:'Weight of evidence (AOP-Wiki)',wiki:true,get:e=>e.w,order:['High','Moderate','Low','Not Specified'],
     name:{'Not Specified':'Not specified'},col:g=>RATING[g]},
  q:{label:'Quantitative understanding (AOP-Wiki)',wiki:true,get:e=>e.q,order:['High','Moderate','Low','Not Specified'],
     name:{'Not Specified':'Not specified'},col:g=>RATING[g]},
  nf:{label:'Fields completed (0\u20138)',
     get:e=>{const N=DATA.meta.nfield.ker,n=e.nf;return n>=N?'all':n===0?'none':(n>=Math.ceil(N*2/3)?'most':(n>=Math.ceil(N/3)?'some':'few'));},
     order:['all','most','some','few','none'],
     name:{all:'All 8 fields',most:'Most fields',some:'Some fields',few:'A few fields',none:'No fields'},
     col:g=>FIELDC[g]},
  j:{label:'Adjacency',get:e=>e.j,order:['adjacent','non-adjacent','unknown'],col:g=>ADJC[g]},
  dir:{label:'Direction across levels',get:e=>e.dir,order:['ascending','same level','descending','level unknown'],col:g=>DIRC[g]},
  ep:{label:'Toxicological endpoint',get:e=>e.ep,order:DATA.meta.endpoints,col:g=>EPC[g]}
};

/* ---------- axes ---------- */
function axisList(){return DATA.axes[kindNow()];}
function axisDef(k){return axisList().find(a=>a.k===k)||axisList()[0];}
function axisValue(o,def){
  if(def.k==='role')return roleOf(o);
  if(def.k==='lo')return o.l||'unknown';
  if(def.k==='uo')return o.ul||'unknown';
  if(def.k==='do'&&ent==='ker')return o.dl||'unknown';
  return o[def.k];
}
function buildScale(def,rows){
  const cats=DATA.cats[def.k];
  if(def.type!=='num'&&cats){const idx={};cats.forEach((c,i)=>idx[c]=i);
    return{cat:true,cats,pos:v=>(idx[v]==null?cats.length:idx[v]),
    // half a band of margin at each end: category 0 sits at the centre of the
    // first band rather than on the axis itself, so jitter cannot push points
    // under the Y labels or past the right edge
    min:-0.5,max:Math.max(1,cats.length-1)+0.5};}
  let mn=Infinity,mx=-Infinity;
  rows.forEach(o=>{const v=axisValue(o,def);if(typeof v==='number'&&isFinite(v)){if(v<mn)mn=v;if(v>mx)mx=v;}});
  if(!isFinite(mn)){mn=0;mx=1;}
  if(mn===mx){mn-=.5;mx+=.5;}
  return{cat:false,min:mn,max:mx,pos:v=>(typeof v==='number'&&isFinite(v)?v:mn)};
}
function hashJit(id,salt){const s=Math.sin(id*12.9898+salt*78.233)*43758.5453;return(s-Math.floor(s))*2-1;}

/* ---------- build ---------- */
function build(){
  if(viz==='data')return;
  const ns=nodeScheme();
  if(viz==='network'){
    const R=DATA.meta.core_r,LK=layoutKey(),POS=DATA.pos[LK];
    const grouped=LK!=='force', cat=grouped?nodeCats(LK):null,
          cen=grouped?(DATA.gcen[LK]||{}):null;
    pts=DATA.ke.map(k=>{
      let x,y;
      if(k.iso){x=k.x*R*isoSpread;y=k.y*R*isoSpread;}
      else{const p=POS[k.id]||[0,0];x=p[0];y=p[1];
        if(grouped){
          // each cluster moves as a rigid body around its own centre, so the
          // separation slider never distorts structure inside a cluster
          const c=cen[cat[k.id]];
          if(c){x=c[0]*clusterSpread+(x-c[0]);y=c[1]*clusterSpread+(y-c[1]);}
        }}
      return{o:k,kind:'ke',x,y,r:2.0+Math.sqrt(k.a)*1.1,g:ns.get(k)};});
    applyGravity(R);
    const ix={};pts.forEach((p,i)=>ix[p.o.id]=i);
    links=DATA.ker.map(e=>({a:ix[e.u],b:ix[e.d],o:e})).filter(l=>l.a!=null&&l.b!=null);
    scaleX=scaleY=null;
  }else{
    const rows=ent==='ke'?DATA.ke:ent==='ker'?DATA.ker:DATA.aop;
    const dx=axisDef(xKey),dy=axisDef(yKey);
    scaleX=buildScale(dx,rows);scaleY=buildScale(dy,rows);
    pts=rows.map(o=>{
      let X=scaleX.pos(axisValue(o,dx)),Y=scaleY.pos(axisValue(o,dy));
      if(scaleX.cat)X+=hashJit(o.id,1)*jit*.42;
      if(scaleY.cat)Y+=hashJit(o.id,2)*jit*.42;
      return{o,kind:ent,ux:X,uy:Y,r:2.0+Math.sqrt(Math.max(1,ent==='aop'?o.k:o.a))*0.95,g:ns.get(o)};
    });
    links=[];
  }
  computeGroups();computeNetGroups();renderLegend();renderEdgeLegend();chrome();
}
function computeNetGroups(){
  netGroups=[];
  if(viz!=='network'||!groupLayout||edgeColourKey==='none')return;
  const cen=DATA.gcen[edgeColourKey],s=EDGE_SCHEMES[edgeColourKey];
  if(!cen||!s)return;
  const R=DATA.meta.core_r;let n=0;
  s.order.forEach(g=>{const c=cen[g];if(!c)return;
    let x=c[0]*clusterSpread,y=c[1]*clusterSpread;
    if(satGrav>0){const r=Math.hypot(x,y);
      if(r>1e-6){const k=gravityK(r,R);x*=k;y*=k;}}
    netGroups.push({g,n:++n,count:c[2],x,y,col:s.col(g),label:(s.name&&s.name[g])||g});});
}
/* Gravity: a radial pull toward the centre acting on EVERY node, strongest at the
   periphery, then renormalised so the core keeps its size - so it redistributes
   the layout rather than merely shrinking the view. */
function gravityK(r,R){return 1/(1+satGrav*r/R);}
function applyGravity(R){
  if(satGrav<=0)return;
  for(let i=0;i<pts.length;i++){
    const p=pts[i],r=Math.hypot(p.x,p.y);
    if(r<1e-6)continue;
    const k=gravityK(r,R);p.x*=k;p.y*=k;
  }
}
/* cluster centroids, for the numbered on-canvas labels */
function computeGroups(){
  groups=[];
  const sc=nodeScheme();
  if(viz!=='cluster'||sc.plain)return;
  const by={};
  pts.forEach(p=>{(by[p.g]=by[p.g]||[]).push(p);});
  let n=0;
  sc.order.forEach(g=>{
    const arr=by[g];if(!arr||!arr.length)return;
    const xs=arr.map(p=>p.ux).sort((a,b)=>a-b),ys=arr.map(p=>p.uy).sort((a,b)=>a-b);
    groups.push({g,n:++n,count:arr.length,
      ux:xs[Math.floor(xs.length/2)],uy:ys[Math.floor(ys.length/2)],
      col:sc.col(g)||C.MIE,label:(sc.name&&sc.name[g])||g});
  });
}

/* ---------- sidebar ---------- */
function nodeSchemesFor(){
  const s=nodeSchemes();
  // 'How endpoint was assigned' belongs to the network view; the cluster view
  // drops it, as asked. It stays available there as a node colour scheme.
  if(viz==='cluster')delete s.es;
  return s;
}
function renderColourSelect(){
  const s=nodeSchemesFor(),sel=byId('selColour');
  if(!(colourKey in s))colourKey='role';
  sel.innerHTML=Object.entries(s).map(([k,v])=>'<option value="'+k+'"'+(k===colourKey?' selected':'')+'>'+v.label+'</option>').join('');
}
function renderEdgeColourSelect(){
  byId('selEdgeColour').innerHTML=Object.entries(EDGE_SCHEMES)
    .map(([k,v])=>'<option value="'+k+'"'+(k===edgeColourKey?' selected':'')+'>'+v.label+'</option>').join('');
}
function renderAxisSelects(){
  const list=axisList();
  if(!list.some(a=>a.k===xKey))xKey=list[0].k;
  if(!list.some(a=>a.k===yKey))yKey=list[1]?list[1].k:list[0].k;
  byId('selX').innerHTML=list.map(a=>'<option value="'+a.k+'"'+(a.k===xKey?' selected':'')+'>'+a.label+'</option>').join('');
  byId('selY').innerHTML=list.map(a=>'<option value="'+a.k+'"'+(a.k===yKey?' selected':'')+'>'+a.label+'</option>').join('');
}
function renderLegend(){
  const sc=nodeScheme(),n={};pts.forEach(p=>n[p.g]=(n[p.g]||0)+1);
  const gnum={};groups.forEach(gr=>gnum[gr.g]=gr.n);
  const showNum=viz==='cluster'&&labelClusters&&groups.length>0;
  byId('legend').innerHTML=sc.order.filter(g=>n[g]).map(g=>{
    const c=sc.col(g),grey=plain.has(g),hid=off.has(g);
    const sw=grey?('background:'+NEUTRAL):(c?'background:'+c:'background:linear-gradient(90deg,'+C.MIE+' 50%,'+C.AO+' 50%)');
    const mark=showNum&&gnum[g]?'<span class="num" style="'+sw+'">'+gnum[g]+'</span>'
                               :'<span class="dot" style="'+sw+'"></span>';
    return '<div class="fi"><input type="checkbox" title="Colour this group"'+
      ' data-g="'+encodeURIComponent(g)+'"'+(grey?'':' checked')+'>'+
      '<label><span class="ell">'+mark+' '+((sc.name&&sc.name[g])||g)+'</span>'+
      '<span class="cnt">'+(n[g]||0).toLocaleString()+'</span></label>'+
      '<button class="eye'+(hid?' off':'')+'" data-eye="'+encodeURIComponent(g)+'"'+
      ' title="'+(hid?'Show':'Hide')+' these in the view" aria-pressed="'+(hid?'true':'false')+'">'+
      (hid?EYE_OFF:EYE_ON)+'</button></div>';}).join('')+(sc.wiki?WIKI_NOTE:'');
  qsa('#pex-legend input').forEach(el=>el.addEventListener('change',e=>{
    const g=decodeURIComponent(e.target.dataset.g);e.target.checked?plain.delete(g):plain.add(g);
    renderLegend();draw();}));
  qsa('#pex-legend button.eye').forEach(el=>el.addEventListener('click',e=>{
    const g=decodeURIComponent(el.dataset.eye);off.has(g)?off.delete(g):off.add(g);
    computeGroups();computeNetGroups();renderLegend();draw();}));
}

function renderEdgeLegend(){
  const s=EDGE_SCHEMES[edgeColourKey],box=byId('edgeLegend'),
        mini=byId('edgeAllNone');
  if(!s||!s.get){box.innerHTML='';mini.style.display='none';
    byId('edgeShowHide').style.display='none';return;}
  mini.style.display='flex';
  byId('edgeShowHide').style.display='flex';
  const n={};DATA.ker.forEach(e=>{const g=s.get(e);n[g]=(n[g]||0)+1;});
  const gnum={};netGroups.forEach(gr=>gnum[gr.g]=gr.n);
  box.innerHTML=s.order.map(g=>{
    const on=edgeOn.has(g),hid=edgeHide.has(g),col=on?s.col(g):NEUTRAL;
    const mark=gnum[g]?'<span class="num" style="background:'+col+'">'+gnum[g]+'</span>'
                      :'<span class="dot" style="background:'+col+'"></span>';
    return '<div class="fi"><input type="checkbox" title="Colour these relationships"'+
      ' data-eg="'+encodeURIComponent(g)+'"'+(on?' checked':'')+'>'+
      '<label><span class="ell">'+mark+' '+((s.name&&s.name[g])||g)+'</span>'+
      '<span class="cnt">'+(n[g]||0).toLocaleString()+'</span></label>'+
      '<button class="eye'+(hid?' off':'')+'" data-eeye="'+encodeURIComponent(g)+'"'+
      ' title="'+(hid?'Show':'Hide')+' these relationships" aria-pressed="'+(hid?'true':'false')+'">'+
      (hid?EYE_OFF:EYE_ON)+'</button></div>';}).join('')+(s.wiki?WIKI_NOTE:'');
  qsa('#pex-edgeLegend input').forEach(el=>el.addEventListener('change',e=>{
    const g=decodeURIComponent(e.target.dataset.eg);e.target.checked?edgeOn.add(g):edgeOn.delete(g);
    renderEdgeLegend();draw();}));
  qsa('#pex-edgeLegend button.eye').forEach(el=>el.addEventListener('click',()=>{
    const g=decodeURIComponent(el.dataset.eeye);edgeHide.has(g)?edgeHide.delete(g):edgeHide.add(g);
    renderEdgeLegend();draw();}));
}

function chrome(){
  const net=viz==='network',dat=viz==='data';
  // Data view: the canvas and every network/scatter control step aside for the
  // release panels, which have their own section.
  byId('dataview').classList.toggle('on',dat);
  byId('cv').style.display=dat?'none':'block';
  byId('zoomctl').style.display=dat?'none':'flex';
  byId('dataSec').style.display=dat?'block':'none';
  ['colourSec','edgeColourSec','appearSec','dispSec2','dispSec','searchSec','axisSec','resetSec'].forEach(id=>{
    const el=byId(id);if(el)el.style.display=dat?'none':'block';});
  if(dat){
    byId('subtitle').innerHTML=
      'Release 2026-10-01 &middot; coverage of the AOP-Wiki across all 35 quarterly releases';
    byId('note').textContent='';
    byId('entityWrap').classList.remove('on');
    byId('axisSec').style.display='none';
    return;
  }
  ['rowEdge','rowOpac','rowIso','rowGrav','rowMinDeg','dispSec','edgeColourSec'].forEach(id=>
    byId(id).style.display=net?'block':'none');
  // the cluster numbers apply to both views: on the scatter they name each group,
  // on the network they mark the grouped-layout anchors, so the toggle is always shown
  byId('labelHint').textContent = net
    ? (groupLayout ? "Numbers mark each cluster's centre in the grouped layout."
                   : 'Turn on "Reorganise network into these clusters" to place numbers.')
    : "Numbers mark each group's centre; the legend lists them.";
  byId('rowGroup').style.display=(net&&edgeColourKey!=='none')?'flex':'none';
  byId('rowSpread').style.display=(net&&groupLayout)?'block':'none';
  byId('axisSec').style.display=net?'none':'block';
  byId('entityWrap').classList.toggle('on',!net);
  byId('apTitle').textContent=net?'Network appearance':'Point appearance';
  const sub=byId('subtitle'),note=byId('note');
  if(net){sub.innerHTML='Release 2026-10-01 &middot; force-directed layout; click a node or a relationship for its card';
    note.textContent='Node area = AOPs containing the key event.';}
  else{const dx=axisDef(xKey),dy=axisDef(yKey);
    sub.innerHTML='Release 2026-10-01 &middot; '+({ke:'key events',ker:'relationships',aop:'AOPs'})[ent]+
      ' &mdash; <strong>'+dy.label+'</strong> against <strong>'+dx.label+'</strong>';
    note.textContent=(dx.k==='cx'&&dy.k==='cy')
      ? 't-SNE axes carry no units; distance is relative only. One endpoint per AOP, from its organ-level adverse outcome where there is one, else from the AOP as a whole; keyword-assigned, not curated.'
      : 'Categorical axes are jittered so overlapping points stay countable.';}
}

/* ---------- draw ---------- */
function resize(){const d=window.devicePixelRatio||1;
  cv.width=stage.clientWidth*d;cv.height=stage.clientHeight*d;
  cv.style.width=stage.clientWidth+'px';cv.style.height=stage.clientHeight+'px';
  ctx.setTransform(d,0,0,d,0,0);
  // The first resize with a real stage is the first chance to frame the graph;
  // fitting before the stage has a size would divide by a zero viewport.
  if(!fittedOnce&&stage.clientWidth>0&&stage.clientHeight>0){fitAll();fittedOnce=true;}
  draw();}
function visible(p){
  if(off.has(p.g))return false;
  if(focusF&&viz==='network'&&!focusF.ke.has(p.o.id))return false;
  if(viz==='network'){if(!showIso&&p.o.dg===0)return false;if(p.o.dg<minDeg)return false;}
  return true;
}
function frame(){
  const W=stage.clientWidth,H=stage.clientHeight;
  if(viz==='network')return{W,H,S:zoom*space,ox:W/2+panX,oy:H/2+panY};
  const iw=Math.max(60,W-PAD.l-PAD.r),ih=Math.max(60,H-PAD.t-PAD.b);
  const sx=iw/((scaleX.max-scaleX.min)||1),sy=ih/((scaleY.max-scaleY.min)||1);
  return{W,H,S:zoom*space,ox:PAD.l+iw/2+panX,oy:PAD.t+ih/2+panY,sx,sy,
    cxm:(scaleX.min+scaleX.max)/2,cym:(scaleY.min+scaleY.max)/2};
}
function place(p,f){
  if(viz==='network')return[p.x*f.S+f.ox,p.y*f.S+f.oy];
  return[((p.ux-f.cxm)*f.sx)*f.S+f.ox,(-(p.uy-f.cym)*f.sy)*f.S+f.oy];
}
function placeU(ux,uy,f){return[((ux-f.cxm)*f.sx)*f.S+f.ox,(-(uy-f.cym)*f.sy)*f.S+f.oy];}
const EMPTY_DASH=[];
function draw(){
  if(viz==='data'){drawData();chrome();return;}
  fitYPad();
  const f=frame(),W=f.W,H=f.H;
  ctx.fillStyle='#fff';ctx.fillRect(0,0,W,H);
  if(viz==='cluster')drawAxes(f);
  const ns=nodeScheme();let drawn=0;
  if(viz==='network'&&showEdges){
    const es=EDGE_SCHEMES[edgeColourKey];ctx.lineCap='round';
    for(let i=0;i<links.length;i++){
      const l=links[i],A=pts[l.a],B=pts[l.b];
      if(focusF&&!focusF.ker.has(l.o.id))continue;
      if(!visible(A)&&!visible(B))continue;
      let col=null;
      if(es&&es.get){const g=es.get(l.o);
        if(edgeHide.has(g))continue;
        if(edgeOn.has(g))col=es.col(g);}
      let _eo=storyHL?(storyHL.ker.has(l.o.id)?Math.max(edgeO,.92):edgeO*STORY_DIM):edgeO;
      let _lit=!!storyLit&&KLEV[l.o.id]===storyLit;
      let _sp=sparkle?sparkA(l.o.id):0;
      if(storyLit){col=_lit?LITC[storyLit]:null;_eo=_lit?LIT_A:edgeO*.5;}
      else if(_sp>0){col=SPARKC;_eo=Math.min(1,edgeO+(1-edgeO)*_sp);}
      ctx.strokeStyle=col?hexA(col,_eo):'rgba(150,155,160,'+_eo.toFixed(2)+')';
      ctx.lineWidth=Math.max(.2,(0.3+Math.log1p(l.o.a)*0.32)*edgeW*(storyLit?(_lit?3.4:1.6):(1+2.4*_sp)));
      // A non-adjacent relationship skips intervening key events, so it is drawn
      // dotted: the dash scales with zoom and thickness to stay readable.
      if(l.o.j==='non-adjacent'){const u=Math.max(1.4,2.2*edgeW*Math.min(2,Math.max(.6,zoom)));
        ctx.setLineDash([u,u*1.25]);}
      else ctx.setLineDash(EMPTY_DASH);
      if(l===hoverEdge){ctx.strokeStyle='#1f2328';ctx.lineWidth=Math.max(1.4,ctx.lineWidth*1.7);}
      const P=place(A,f),Q=place(B,f);
      ctx.beginPath();ctx.moveTo(P[0],P[1]);ctx.lineTo(Q[0],Q[1]);ctx.stroke();
      if(showArrow&&zoom>1.6){ctx.setLineDash(EMPTY_DASH);
        const a=Math.atan2(Q[1]-P[1],Q[0]-P[0]),rB=Math.max(1,B.r*size*Math.min(2.2,Math.sqrt(zoom)));
        const hx=Q[0]-Math.cos(a)*rB,hy=Q[1]-Math.sin(a)*rB,hl=Math.min(14,6+edgeW*2.2);
        ctx.beginPath();ctx.moveTo(hx,hy);ctx.lineTo(hx-Math.cos(a-0.4)*hl,hy-Math.sin(a-0.4)*hl);
        ctx.moveTo(hx,hy);ctx.lineTo(hx-Math.cos(a+0.4)*hl,hy-Math.sin(a+0.4)*hl);ctx.stroke();}
    }
  }
  ctx.setLineDash(EMPTY_DASH);  ctx.globalAlpha=nodeO;
  for(let i=0;i<pts.length;i++){
    const p=pts[i];if(!visible(p))continue;
    const q=place(p,f),x=q[0],y=q[1];let r=Math.max(.7,p.r*size*Math.min(2.2,Math.sqrt(zoom)));
    if(storyHL)r=storyHL.ke.has(p.o.id)?Math.max(r,5):r;
    const _unrev=!storyLit&&!!REVEALED&&!REVEALED.has(p.o.id);
    const _nsp=_unrev?isoA(p.o.id):0;
    if(_nsp>0)r=r*(1+.9*_nsp);
    ctx.globalAlpha=storyLit? .12 :(storyHL?(storyHL.ke.has(p.o.id)?1:nodeO*STORY_DIM):nodeO);
    if(x<-30||y<-30||x>W+30||y>H+30)continue;
    drawn++;
    const c=_nsp>0?SPARKC:((storyLit||_unrev)?NEUTRAL:(plain.has(p.g)?NEUTRAL:ns.col(p.g)));
    if(c===null){const rr=p.o.r||['KE'],st=Math.PI*2/rr.length;
      for(let j=0;j<rr.length;j++){ctx.fillStyle=_nsp>0?SPARKC:(C[rr[j]]||C.GREY);ctx.beginPath();ctx.moveTo(x,y);
        ctx.arc(x,y,r,-Math.PI/2+j*st,-Math.PI/2+(j+1)*st);ctx.closePath();ctx.fill();}
    }else{ctx.fillStyle=c;ctx.beginPath();ctx.arc(x,y,r,0,6.2832);ctx.fill();}
    if(stroke>0){ctx.strokeStyle='rgba(31,35,40,.55)';ctx.lineWidth=stroke;ctx.stroke();}
    if(storyHL&&storyHL.ke.has(p.o.id)){ctx.strokeStyle='#1f2328';ctx.lineWidth=1.4;
      ctx.beginPath();ctx.arc(x,y,r+3,0,6.2832);ctx.stroke();}
    if(hover===p){ctx.strokeStyle='#1f2328';ctx.lineWidth=1.8;ctx.beginPath();ctx.arc(x,y,r+3,0,6.2832);ctx.stroke();}
  }
  ctx.globalAlpha=1;
  if(viz==='cluster'&&labelClusters)drawClusterLabels(f);
  if(focusF&&viz==='cluster')markFocus(f);
  if(viz==='network'&&groupLayout&&labelClusters)drawNetLabels(f);
  byId('s4').textContent=drawn.toLocaleString();
}
/* A numbered disc plus the group's NAME beside it. The control says "number and
   name the clusters", so the name belongs on the canvas, not only in the legend;
   it is drawn with a white halo so it stays readable over dense points. */
/* In the cluster view the filter does not hide the rest of the cloud - it rings
   the selected entity, so you can see where it sits among its peers. */
function markFocus(f){
  const set=new Set();
  focusList.forEach(s=>{const fs=focusSets(s);
    if(ent==='aop'){if(s.k==='aop')set.add(s.id);}
    else if(ent==='ker')fs.ker.forEach(x=>set.add(x));
    else fs.ke.forEach(x=>set.add(x));});
  ctx.lineWidth=2;ctx.strokeStyle='#1f2328';
  pts.forEach(p=>{if(!set.has(p.o.id)||!visible(p))return;
    const q=place(p,f);ctx.beginPath();ctx.arc(q[0],q[1],Math.max(6,p.r*size*2.1),0,6.2832);ctx.stroke();});
}
function drawBadge(x,y,n,label,ring){
  ctx.font='700 12px -apple-system,sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';
  const txt=String(n),R=Math.max(10,ctx.measureText(txt).width/2+7);
  ctx.fillStyle='rgba(255,255,255,.92)';ctx.beginPath();ctx.arc(x,y,R,0,6.2832);ctx.fill();
  ctx.strokeStyle=ring;ctx.lineWidth=2;ctx.stroke();
  ctx.fillStyle='#1f2328';ctx.fillText(txt,x,y+.5);
  ctx.font='600 11.5px -apple-system,sans-serif';ctx.textAlign='left';
  ctx.lineWidth=3.5;ctx.strokeStyle='rgba(255,255,255,.95)';ctx.lineJoin='round';
  ctx.strokeText(label,x+R+5,y+.5);
  ctx.fillStyle='#1f2328';ctx.fillText(label,x+R+5,y+.5);
}
function drawNetLabels(f){
  ctx.globalAlpha=labelO;
  netGroups.forEach(gr=>{
    const x=gr.x*f.S+f.ox,y=gr.y*f.S+f.oy;
    if(x<-20||x>f.W+20||y<-20||y>f.H+20)return;
    drawBadge(x,y,gr.n,gr.label,edgeOn.has(gr.g)?gr.col:'#1f2328');});
  ctx.globalAlpha=1;
}
function drawClusterLabels(f){
  ctx.globalAlpha=labelO;
  groups.forEach(gr=>{
    if(off.has(gr.g))return;
    const q=placeU(gr.ux,gr.uy,f),x=q[0],y=q[1];
    if(x<PAD.l-12||x>f.W+12||y<-12||y>f.H-PAD.b+24)return;
    drawBadge(x,y,gr.n,gr.label,plain.has(gr.g)?'#1f2328':(gr.col||'#1f2328'));
  });
  ctx.globalAlpha=1;
}
function hexA(h,a){const n=parseInt(h.slice(1),16);
  return 'rgba('+(n>>16&255)+','+(n>>8&255)+','+(n&255)+','+a.toFixed(2)+')';}
function drawAxes(f){
  const dx=axisDef(xKey),dy=axisDef(yKey),W=f.W,H=f.H,base=H-PAD.b;
  ctx.strokeStyle='#eceee9';ctx.lineWidth=1;ctx.font='10px -apple-system,sans-serif';
  const ticks=sc=>{if(sc.cat)return sc.cats.map((c,i)=>[i,c]);
    const out=[],n=6,step=(sc.max-sc.min)/n;
    for(let i=0;i<=n;i++){const v=sc.min+step*i;
      out.push([v,Math.abs(v)>=100?v.toFixed(0):(Math.abs(v)>=1?v.toFixed(1):v.toFixed(2))]);}
    return out;};
  ctx.fillStyle='#9aa0a6';
  ticks(scaleX).forEach(([v,lab])=>{const X=placeU(v,0,f)[0];if(X<PAD.l-4||X>W-4)return;
    ctx.beginPath();ctx.moveTo(X,PAD.t-6);ctx.lineTo(X,base);ctx.stroke();
    const s=String(lab);
    ctx.save();ctx.translate(X,base+7);
    if(scaleX.cat||s.length>7){ctx.rotate(-0.62);ctx.textAlign='right';ctx.textBaseline='middle';}
    else{ctx.textAlign='center';ctx.textBaseline='top';}
    ctx.fillText(s.slice(0,30),0,0);ctx.restore();});
  ctx.textAlign='right';ctx.textBaseline='middle';
  ticks(scaleY).forEach(([v,lab])=>{const Y=placeU(0,v,f)[1];if(Y<PAD.t-4||Y>base+4)return;
    ctx.beginPath();ctx.moveTo(PAD.l-6,Y);ctx.lineTo(W-PAD.r,Y);ctx.stroke();
    ctx.fillText(String(lab).slice(0,34),PAD.l-10,Y);});
  ctx.strokeStyle='#d7d9d3';ctx.beginPath();ctx.moveTo(PAD.l-6,base);ctx.lineTo(W-PAD.r,base);ctx.stroke();
  ctx.fillStyle='#4b5157';ctx.font='600 11px -apple-system,sans-serif';
  ctx.textAlign='center';ctx.textBaseline='bottom';ctx.fillText(dx.label,PAD.l+(W-PAD.l-PAD.r)/2,H-5);
  ctx.save();ctx.translate(12,PAD.t+(base-PAD.t)/2);ctx.rotate(-Math.PI/2);
  ctx.textBaseline='top';ctx.fillText(dy.label,0,0);ctx.restore();
}

/* ---------- picking ---------- */
function pickNode(mx,my){
  fitYPad();
  const f=frame();let best=null,bd=1e9;
  for(let i=0;i<pts.length;i++){const p=pts[i];if(!visible(p))continue;
    const q=place(p,f),dx=q[0]-mx,dy=q[1]-my,d=dx*dx+dy*dy;
    const r=Math.max(5,p.r*size*Math.min(2.2,Math.sqrt(zoom))+3);
    if(d<r*r&&d<bd){bd=d;best=p;}}
  return best;
}
function pickEdge(mx,my){
  fitYPad();
  if(viz!=='network'||!showEdges)return null;
  const f=frame();let best=null,bd=36;
  for(let i=0;i<links.length;i++){
    const l=links[i],A=pts[l.a],B=pts[l.b];
    if(focusF&&!focusF.ker.has(l.o.id))continue;
    if(!visible(A)&&!visible(B))continue;
    const es0=EDGE_SCHEMES[edgeColourKey];
    if(es0&&es0.get&&edgeHide.has(es0.get(l.o)))continue;
    const P=place(A,f),Q=place(B,f),vx=Q[0]-P[0],vy=Q[1]-P[1],len=vx*vx+vy*vy;
    let tt=len?((mx-P[0])*vx+(my-P[1])*vy)/len:0;tt=Math.max(0,Math.min(1,tt));
    const px=P[0]+vx*tt-mx,py=P[1]+vy*tt-my,d=px*px+py*py;
    if(d<bd){bd=d;best=l;}}
  return best;
}

/* ---------- tooltips ---------- */
function esc(s){return(s||'').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));}
function tipFor(p){const o=p.o;
  if(p.kind==='ke')return '<div class="t">KE '+o.id+' &mdash; '+esc(o.n)+'</div><div class="m">'+
    o.r.join(' + ')+' &middot; '+(o.l||'level not set')+' &middot; '+esc(o.ep)+' &middot; in '+o.a+' AOP'+(o.a===1?'':'s')+
    ' &middot; '+o.dg+' relationship'+(o.dg===1?'':'s')+' &middot; '+o.nf+'/'+DATA.meta.nfield.ke+' fields</div>';
  if(p.kind==='ker')return edgeTip(o);
  return '<div class="t">AOP '+o.id+' &mdash; '+esc(o.n)+'</div><div class="m">'+o.s+' &middot; '+esc(o.ep)+
    ' &middot; '+o.k+' key events &middot; '+o.kr+' relationships &middot; '+o.nf+'/'+DATA.meta.nfield.aop+' fields</div>';}
function edgeTip(e){const u=keById[e.u],d=keById[e.d];
  return '<div class="t">KER '+e.id+'</div><div class="m">KE '+e.u+' '+esc(u?u.n:'')+'<br>&darr;<br>KE '+e.d+' '+esc(d?d.n:'')+
   '<br>WoE '+e.w+' &middot; QU '+e.q+' &middot; '+e.j+' &middot; '+e.dir+' &middot; '+e.nf+'/'+DATA.meta.nfield.ker+
   ' fields &middot; in '+e.a+' AOP'+(e.a===1?'':'s')+'</div>';}

/* ---------- cards ---------- */
const modal=byId('modal'),mb=byId('mb');
function badge(v){const c=RATING[v]||'#c9ccc6';
  return '<span class="badge" style="border-color:'+c+';background:'+c+'22">'+(v==='Not Specified'?'Not specified':v)+'</span>';}
function aopTags(ids){if(!ids||!ids.length)return '<span class="k">none</span>';
  return ids.map(i=>'<a class="tag" href="https://aopwiki.org/aops/'+i+'" target="_blank" rel="noopener">AOP '+i+
    (aopById[i]?' &middot; '+esc(aopById[i].n.slice(0,44)):'')+'</a>').join('');}
function fieldList(kind,f,nf){
  const names=DATA.fields[kind],N=names.length;
  const pct=Math.round(nf/N*100),c=nf>=N?'#8cba6e':nf===0?'#eebcaa':'#f0cf6a';
  return '<div class="fsum"><strong>'+nf+' of '+N+'</strong> fields completed'+
    '<div class="bar"><i style="width:'+Math.max(2,pct)+'%;background:'+c+'"></i></div></div>'+
    names.map((nm,i)=>'<div class="fl"><span class="ck" style="background:'+(f[i]?'#8cba6e':'#d4d7d2')+'">'+
      (f[i]?'\u2713':'')+'</span><span>'+nm+'</span></div>').join('');
}
function head(title,sub,url,linkText){
  return '<div class="mhead"><div class="mt">'+title+'</div><div class="mid">'+sub+'</div>'+
    '<a class="mlink" href="'+url+'" target="_blank" rel="noopener">'+linkText+' &rarr;</a></div>';
}
function openKE(o){
  mb.innerHTML=head(esc(o.n),'Key event '+o.id,'https://aopwiki.org/events/'+o.id,'Open KE '+o.id+' on AOP-Wiki')+
   '<div class="ms"><h4>Classification</h4><div class="kv">'+
     '<div class="k">Role in AOPs</div><div>'+o.r.join(', ')+'</div>'+
     '<div class="k">Biological level</div><div>'+(o.l||'not set in the release')+'</div>'+
     '<div class="k">Cell term</div><div>'+(esc(o.cl)||'<span class="k">not set</span>')+'</div>'+
     '<div class="k">Organ term</div><div>'+(esc(o.og)||'<span class="k">not set</span>')+'</div>'+
     '<div class="k">Endpoint</div><div>'+esc(o.ep)+'<div class="k" style="margin-top:3px;font-weight:400">assigned from '+esc(o.esf||o.es)+'</div></div>'+
     '<div class="k">Ontology terms</div><div>'+o.nt+'</div>'+
     '<div class="k">Created</div><div>'+(o.yr||'unknown')+'</div></div></div>'+
   '<div class="ms"><h4>Position in the network</h4><div class="kv">'+
     '<div class="k">Relationships</div><div>'+o.dg+' total &middot; '+o.di+' incoming &middot; '+o.do+' outgoing</div>'+
     '<div class="k">AOPs containing it</div><div>'+o.a+'</div></div></div>'+
   '<div class="ms"><h4>Fields completed</h4>'+fieldList('ke',o.f,o.nf)+'</div>'+
   '<div class="ms"><h4>Appears in</h4>'+aopTags(o.ao)+'</div>';
  modal.classList.add('on');
}
function openKER(e){
  const u=keById[e.u],d=keById[e.d];
  mb.innerHTML=head('KE '+e.u+' &rarr; KE '+e.d,'Key event relationship '+e.id,
      'https://aopwiki.org/relationships/'+e.id,'Open KER '+e.id+' on AOP-Wiki')+
   '<div class="ms"><h4>Linked key events</h4><div class="kv">'+
     '<div class="k">Upstream</div><div><a class="tag" href="https://aopwiki.org/events/'+e.u+'" target="_blank" rel="noopener">KE '+e.u+'</a> '+esc(u?u.n:'')+'<br><span class="k">'+(e.ul||'level not set')+'</span></div>'+
     '<div class="k">Downstream</div><div><a class="tag" href="https://aopwiki.org/events/'+e.d+'" target="_blank" rel="noopener">KE '+e.d+'</a> '+esc(d?d.n:'')+'<br><span class="k">'+(e.dl||'level not set')+'</span></div>'+
     '<div class="k">Across levels</div><div>'+e.dir+(e.sp!=null?' (span '+(e.sp>0?'+':'')+e.sp+')':'')+'</div>'+
     '<div class="k">Adjacency</div><div>'+e.j+'</div></div></div>'+
   '<div class="ms"><h4>Confidence as declared on AOP-Wiki (best across parent AOPs)</h4><div class="kv">'+
     '<div class="k">Weight of evidence (AOP-Wiki)</div><div>'+badge(e.w)+'</div>'+
     '<div class="k">Quantitative understanding (AOP-Wiki)</div><div>'+badge(e.q)+'</div></div></div>'+
   '<div class="ms"><h4>Fields completed</h4>'+fieldList('ker',e.f,e.nf)+'</div>'+
   '<div class="ms"><h4>Context</h4><div class="kv">'+
     '<div class="k">Endpoint</div><div>'+esc(e.ep)+'<div class="k" style="margin-top:3px;font-weight:400">assigned from '+esc(e.esf||e.es)+'</div></div>'+
     '<div class="k">Created</div><div>'+(e.yr||'unknown')+'</div></div></div>'+
   '<div class="ms"><h4>Appears in '+e.a+' AOP'+(e.a===1?'':'s')+'</h4>'+aopTags(e.ao)+'</div>';
  modal.classList.add('on');
}
function openAOP(o){
  mb.innerHTML=head(esc(o.n),'AOP '+o.id,'https://aopwiki.org/aops/'+o.id,'Open AOP '+o.id+' on AOP-Wiki')+
   '<div class="ms"><h4>Status and scope</h4><div class="kv">'+
     '<div class="k">OECD status</div><div><span class="badge" style="border-color:'+STATUSC[o.s]+';background:'+STATUSC[o.s]+'22">'+o.s+'</span></div>'+
     '<div class="k">Endpoint</div><div>'+esc(o.ep)+'<div class="k" style="margin-top:3px;font-weight:400">assigned from '+esc(o.esf||o.es)+'</div></div>'+
     '<div class="k">Key events</div><div>'+o.k+' ('+o.mi+' MIE, '+o.ao+' AO)</div>'+
     '<div class="k">Relationships declared</div><div>'+o.kr+'</div>'+
     '<div class="k">Created</div><div>'+(o.yr||'unknown')+'</div></div></div>'+
   '<div class="ms"><h4>Fields completed</h4>'+fieldList('aop',o.f,o.nf)+'</div>'+
   '<div class="ms"><h4>Assessment coverage</h4><div class="kv">'+
     '<div class="k">KERs with a WoE rating</div><div>'+o.nr+' of '+o.kr+
       '<div class="bar"><i style="width:'+Math.max(2,Math.round(o.fr*100))+'%;background:'+(o.fr>=.99?'#8cba6e':o.fr>0?'#f0cf6a':'#eebcaa')+'"></i></div></div>'+
'</div></div>';
  modal.classList.add('on');
}
byId('mx').addEventListener('click',()=>modal.classList.remove('on'));
modal.addEventListener('click',e=>{if(e.target===modal)modal.classList.remove('on');});
on(window,'keydown',e=>{if(e.key==='Escape')modal.classList.remove('on');});

/* ---------- interaction ---------- */
cv.addEventListener('mousemove',e=>{
  const b=cv.getBoundingClientRect(),mx=e.clientX-b.left,my=e.clientY-b.top;
  if(drag){panX+=e.clientX-lx;panY+=e.clientY-ly;lx=e.clientX;ly=e.clientY;moved++;draw();return;}
  const p=pickNode(mx,my),l=p?null:pickEdge(mx,my);
  if(p!==hover||l!==hoverEdge){hover=p;hoverEdge=l;draw();}
  cv.classList.toggle('hot',!!(p||l));
  const html=p?tipFor(p):(l?edgeTip(l.o):null);
  if(html){tip.innerHTML=html;tip.style.display='block';
    tip.style.left=Math.min(mx+15,stage.clientWidth-tip.offsetWidth-6)+'px';
    tip.style.top=Math.max(4,Math.min(my+15,stage.clientHeight-tip.offsetHeight-6))+'px';
  }else tip.style.display='none';
});
cv.addEventListener('mouseleave',()=>{tip.style.display='none';hover=null;hoverEdge=null;draw();});
cv.addEventListener('mousedown',e=>{drag=true;moved=0;lx=e.clientX;ly=e.clientY;cv.classList.add('drag');tip.style.display='none';});
on(window,'mouseup',()=>{drag=false;cv.classList.remove('drag');});
cv.addEventListener('click',e=>{
  if(moved>2)return;
  const b=cv.getBoundingClientRect(),mx=e.clientX-b.left,my=e.clientY-b.top;
  const p=pickNode(mx,my);
  if(p){p.kind==='ke'?openKE(p.o):p.kind==='ker'?openKER(p.o):openAOP(p.o);return;}
  const l=pickEdge(mx,my);if(l)openKER(l.o);
});
cv.addEventListener('wheel',e=>{
  e.preventDefault();
  const b=cv.getBoundingClientRect(),mx=e.clientX-b.left,my=e.clientY-b.top;
  const W=stage.clientWidth,H=stage.clientHeight,fa=e.deltaY>0?0.86:1.16;
  const nz=Math.max(0.05,Math.min(400,zoom*fa)),k=nz/zoom;
  panX=mx-W/2-(mx-W/2-panX)*k;panY=my-H/2-(my-H/2-panY)*k;
  zoom=nz;draw();
},{passive:false});

function bind(id,val,fmt,set,rebuild){
  const el=byId(id);
  el.addEventListener('input',()=>{const v=parseFloat(el.value);set(v);
    byId(val).textContent=fmt(v);if(rebuild)build();draw();});
}
bind('rSize','vSize',v=>v.toFixed(1)+'\u00d7',v=>size=v);
bind('rSpace','vSpace',v=>v.toFixed(2)+'\u00d7',v=>space=v);
bind('rEdge','vEdge',v=>v.toFixed(1)+'\u00d7',v=>edgeW=v);
bind('rOpac','vOpac',v=>Math.round(v)+'%',v=>edgeO=v/100);
bind('rNodeOpac','vNodeOpac',v=>Math.round(v)+'%',v=>nodeO=v/100);
bind('rStroke','vStroke',v=>v.toFixed(1),v=>stroke=v);
bind('rMinDeg','vMinDeg',v=>String(v),v=>minDeg=v);
bind('rIso','vIso',v=>v.toFixed(2)+'\u00d7',v=>isoSpread=v,true);
bind('rGrav','vGrav',v=>v.toFixed(2),v=>satGrav=v,true);
bind('rSpread','vSpread2',v=>v.toFixed(2)+'\u00d7',v=>clusterSpread=v,true);
bind('rLabelOpac','vLabelOpac',v=>Math.round(v)+'%',v=>labelO=v/100);
bind('rJit','vJit',v=>v.toFixed(2),v=>jit=v,true);
byId('cEdges').addEventListener('change',e=>{showEdges=e.target.checked;draw();});
byId('cIso').addEventListener('change',e=>{showIso=e.target.checked;draw();});
byId('cArrow').addEventListener('change',e=>{showArrow=e.target.checked;draw();});
byId('cLabel').addEventListener('change',e=>{labelClusters=e.target.checked;renderLegend();chrome();draw();});
byId('bReset').addEventListener('click',()=>{if(focusList.length)clearFocus();else{fitAll();draw();}});
byId('selColour').addEventListener('change',e=>{colourKey=e.target.value;off.clear();build();draw();});
byId('selEdgeColour').addEventListener('change',e=>{
  edgeColourKey=e.target.value;const s=EDGE_SCHEMES[edgeColourKey];
  edgeOn=new Set(s&&s.order?s.order:[]);
  if(edgeColourKey==='none'){groupLayout=false;byId('cGroup').checked=false;}
  build();draw();});
byId('cGroup').addEventListener('change',e=>{groupLayout=e.target.checked;build();draw();});
byId('eAll').addEventListener('click',()=>{
  const s=EDGE_SCHEMES[edgeColourKey];edgeOn=new Set(s&&s.order?s.order:[]);renderEdgeLegend();draw();});
byId('eNone').addEventListener('click',()=>{edgeOn.clear();renderEdgeLegend();draw();});
byId('eShow').addEventListener('click',()=>{edgeHide.clear();renderEdgeLegend();draw();});
byId('eHide').addEventListener('click',()=>{
  const s=EDGE_SCHEMES[edgeColourKey];edgeHide=new Set(s&&s.order?s.order:[]);renderEdgeLegend();draw();});
byId('nAll').addEventListener('click',()=>{plain.clear();renderLegend();draw();});
byId('nNone').addEventListener('click',()=>{
  plain=new Set(nodeScheme().order);renderLegend();draw();});
byId('nShow').addEventListener('click',()=>{
  off.clear();computeGroups();computeNetGroups();renderLegend();draw();});
byId('nHide').addEventListener('click',()=>{
  off=new Set(nodeScheme().order);computeGroups();computeNetGroups();renderLegend();draw();});
byId('selX').addEventListener('change',e=>{xKey=e.target.value;build();draw();});
byId('selY').addEventListener('change',e=>{yKey=e.target.value;build();draw();});
qsa('#pex-vizSeg button').forEach(b=>b.addEventListener('click',()=>{
  qsa('#pex-vizSeg button').forEach(x=>x.classList.remove('active'));
  b.classList.add('active');viz=b.dataset.viz;off.clear();plain.clear();zoom=1;panX=0;panY=0;
  // The cluster view opens on AOPs: the endpoint is assigned per AOP, so that is
  // the level the embedding is about; key events and relationships inherit it.
  if(viz==='cluster'){ent='aop';xKey='cx';yKey='cy';
    qsa('#pex-entSeg button').forEach(x=>
      x.classList.toggle('active',x.dataset.ent==='aop'));}
  renderColourSelect();renderAxisSelects();build();draw();}));
qsa('#pex-entSeg button').forEach(b=>b.addEventListener('click',()=>{
  qsa('#pex-entSeg button').forEach(x=>x.classList.remove('active'));
  b.classList.add('active');ent=b.dataset.ent;off.clear();zoom=1;panX=0;panY=0;
  xKey='cx';yKey='cy';renderColourSelect();renderAxisSelects();build();draw();}));
on(window,'resize',resize);

/* ---------- search ---------- */
const KENAME={};DATA.ke.forEach(k=>KENAME[k.id]=k.n);
const INDEX=(()=>{const out=[];
  DATA.aop.forEach(a=>out.push({k:'aop',id:a.id,t:a.n||('AOP '+a.id),s:'AOP '+a.id,o:a}));
  DATA.ke.forEach(k=>out.push({k:'ke',id:k.id,t:k.n||('Key event '+k.id),s:'KE '+k.id,o:k}));
  DATA.ker.forEach(e=>out.push({k:'ker',id:e.id,
    t:(KENAME[e.u]||('KE '+e.u))+' \u2192 '+(KENAME[e.d]||('KE '+e.d)),s:'KER '+e.id,o:e}));
  out.forEach(r=>r.lt=r.t.toLowerCase());
  return out;})();
let focusList=[],sugList=[],sugIx=-1;
function searchIndex(q){
  const s=q.trim().toLowerCase();if(!s)return [];
  const m=s.match(/^(aop|ke|ker|event|relationship)?\s*:?\s*(\d+)$/);
  const hits=[];
  for(let i=0;i<INDEX.length;i++){const r=INDEX[i];
    let sc=-1;
    if(m&&String(r.id)===m[2]){
      const want=m[1]==='event'?'ke':m[1]==='relationship'?'ker':m[1];
      sc=(!want||want===r.k)?0:3;
    }else if(r.lt.startsWith(s))sc=1;
    else if(r.lt.indexOf(s)>=0)sc=2;
    if(sc>=0)hits.push([sc,r]);
    if(hits.length>600)break;
  }
  hits.sort((a,b)=>a[0]-b[0]||a[1].t.length-b[1].t.length);
  return hits.slice(0,14).map(h=>h[1]);
}
function renderSugg(){
  const box=byId('sugg');
  if(!sugList.length){box.innerHTML='<div class="sgrow"><span class="none">No match in this release.</span></div>';
    box.classList.add('on');placeSugg();return;}
  box.innerHTML=sugList.map((r,i)=>
    '<div class="sgrow'+(i===sugIx?' sel':'')+'" data-i="'+i+'">'+
    '<span class="kind '+r.k+'">'+(r.k==='ker'?'KER':r.k.toUpperCase())+'</span>'+
    '<span class="t">'+esc(r.t)+'</span><span class="s">'+r.s+'</span></div>').join('');
  box.classList.add('on');placeSugg();
  qsa('#pex-sugg .sgrow').forEach(el=>el.addEventListener('mousedown',ev=>{
    ev.preventDefault();const i=+el.dataset.i;if(sugList[i])applyFocus(sugList[i]);}));
}
/* The panel scrolls, and a scrolling box clips anything its children overflow -
   which cut the result list off on the left and at the panel's bottom edge. The
   list is therefore positioned against the VIEWPORT and measured from the input,
   so it can extend over the canvas and use the full height below. */
function placeSugg(){
  const box=byId('sugg');
  if(!box.classList.contains('on'))return;
  const r=byId('q').getBoundingClientRect();
  const vw=window.innerWidth,vh=window.innerHeight;
  const w=Math.min(460,Math.max(240,vw-24));
  let left=r.right-w;
  if(left+w>vw-12)left=vw-12-w;   // clamp the right edge too, not just the left
  if(left<12)left=12;
  box.style.left=Math.round(left)+'px';
  box.style.top=Math.round(r.bottom+6)+'px';
  box.style.width=Math.round(w)+'px';
  box.style.maxHeight=Math.round(Math.max(150,Math.min(420,vh-r.bottom-20)))+'px';
}
function closeSugg(){byId('sugg').classList.remove('on');sugIx=-1;}
/* What a selection restricts the network to. An AOP uses its OWN key-event and
   relationship lists (a key event's AOP list is capped in the payload, so the
   AOP side is the exact one); a key event brings its direct relationships with
   it, so you see it in context rather than alone. */
function focusSets(sel){
  if(!sel)return null;
  if(sel.k==='aop')return{ke:new Set(sel.o.kes||[]),ker:new Set(sel.o.kr||[]),
    label:'AOP '+sel.id,text:sel.t};
  if(sel.k==='ker')return{ke:new Set([sel.o.u,sel.o.d]),ker:new Set([sel.id]),
    label:'Relationship '+sel.id,text:sel.t};
  const ke=new Set([sel.id]),ker=new Set();
  DATA.ker.forEach(e=>{if(e.u===sel.id||e.d===sel.id){ker.add(e.id);ke.add(e.u);ke.add(e.d);}});
  return{ke,ker,label:'Key event '+sel.id,text:sel.t,centre:sel.id};
}
let focusF=null;
/* The filter is cumulative: each selection keeps its own chip, and what the
   network shows is the UNION of their key events and relationships. Removing one
   chip leaves the rest in place. */
function rebuildFocus(){
  if(!focusList.length){focusF=null;return;}
  const ke=new Set(),ker=new Set();
  focusList.forEach(s=>{const f=focusSets(s);
    f.ke.forEach(x=>ke.add(x));f.ker.forEach(x=>ker.add(x));});
  focusF={ke,ker};
}
function applyFocus(sel){
  if(!focusList.some(s=>s.k===sel.k&&s.id===sel.id))focusList.push(sel);
  rebuildFocus();
  byId('q').value='';closeSugg();
  renderChips();off.clear();build();
  if(focusF&&viz==='network'){zoom=1;panX=0;panY=0;fitFocus();}
  draw();
}
function removeFocus(i){
  focusList.splice(i,1);rebuildFocus();renderChips();build();
  if(focusF&&viz==='network'){zoom=1;panX=0;panY=0;fitFocus();}else fitAll();
  draw();
}
function clearFocus(){
  focusList=[];focusF=null;renderChips();
  // clearing has to zoom back out too, or the whole network returns while the
  // view is still parked on the last selection
  build();fitAll();draw();
}
function renderChips(){
  const c=byId('chip');
  if(!focusList.length){c.innerHTML='';c.style.display='none';return;}
  c.style.display='flex';
  c.innerHTML=focusList.map((s,i)=>{
    const f=focusSets(s);
    return '<span class="fchip"><b>'+f.label+'</b><span class="t">'+esc(f.text.slice(0,44))+
      '</span><button class="x" data-ci="'+i+'" title="Remove this one">&times;</button></span>';}).join('')+
    '<button class="clearall">Clear all ('+focusList.length+')</button>';
  qsa('#pex-chip button.x').forEach(b=>b.addEventListener('click',()=>removeFocus(+b.dataset.ci)));
  qsa('#pex-chip button.clearall').forEach(b=>b.addEventListener('click',clearFocus));
}
/* Fit every visible node on screen: the opening view and what the centre button
   returns to. Derived from the content bounding box rather than a fixed zoom, so
   the whole network - core plus the satellite components and the unconnected ring
   - is framed whatever the window size, and nothing is clipped off the edges. */
let fittedOnce=false;
function fitAll(){
  // Cluster mode places points through the axis scales, which already map the
  // data range onto the padded rect - zoom 1 IS the fitted frame there, and
  // fitting on p.x/p.y (the network coordinates) would be meaningless.
  if(viz!=='network'){zoom=1;panX=0;panY=0;return;}
  const vis=pts.filter(p=>visible(p));
  if(!vis.length)return;
  let x0=Infinity,x1=-Infinity,y0=Infinity,y1=-Infinity;
  for(let i=0;i<vis.length;i++){const p=vis[i];
    if(p.x<x0)x0=p.x;if(p.x>x1)x1=p.x;if(p.y<y0)y0=p.y;if(p.y>y1)y1=p.y;}
  const W=stage.clientWidth,H=stage.clientHeight;
  if(!W||!H)return;
  const cx=(x0+x1)/2,cy=(y0+y1)/2;
  const w=Math.max(40,x1-x0),h=Math.max(40,y1-y0);
  zoom=Math.max(0.05,Math.min(400,0.92*Math.min(W/w,H/h)/space));
  panX=-cx*zoom*space;panY=-cy*zoom*space;
}
/* Centre and scale the view on whatever the filter left visible. */
function fitFocus(){
  const vis=pts.filter(p=>visible(p));
  if(!vis.length)return;
  const xs=vis.map(p=>p.x),ys=vis.map(p=>p.y);
  const cx=(Math.min(...xs)+Math.max(...xs))/2,cy=(Math.min(...ys)+Math.max(...ys))/2;
  const w=Math.max(40,Math.max(...xs)-Math.min(...xs)),h=Math.max(40,Math.max(...ys)-Math.min(...ys));
  const W=stage.clientWidth,H=stage.clientHeight;
  zoom=Math.max(0.15,Math.min(14,0.82*Math.min(W/w,H/h)/space));
  panX=-cx*zoom*space;panY=-cy*zoom*space;
}
byId('q').addEventListener('input',e=>{sugList=searchIndex(e.target.value);sugIx=-1;
  if(e.target.value.trim())renderSugg();else closeSugg();});
byId('q').addEventListener('keydown',e=>{
  if(e.key==='ArrowDown'){e.preventDefault();sugIx=Math.min(sugList.length-1,sugIx+1);renderSugg();}
  else if(e.key==='ArrowUp'){e.preventDefault();sugIx=Math.max(0,sugIx-1);renderSugg();}
  else if(e.key==='Enter'){const r=sugList[sugIx<0?0:sugIx];if(r)applyFocus(r);}
  else if(e.key==='Escape'){closeSugg();byId('q').blur();}});
byId('q').addEventListener('blur',()=>setTimeout(closeSugg,120));
// a viewport-positioned list has to follow the input when the panel scrolls
byId('side').addEventListener('scroll',placeSugg);
on(window,'resize',placeSugg);

/* Zoom and centre buttons over the canvas. They are an addition, not a
   replacement: the wheel still zooms and dragging still pans. Zooming by button
   scales the pan with it, so the viewport centre stays put instead of the graph
   sliding away. */
function zoomBy(k){
  const nz=Math.max(0.05,Math.min(400,zoom*k));
  const r=nz/zoom;
  zoom=nz;panX*=r;panY*=r;
  const el=byId('rZoom');
  if(el)el.value=nz;
  draw();
}
byId('zIn').addEventListener('click',()=>zoomBy(1.3));
byId('zOut').addEventListener('click',()=>zoomBy(1/1.3));
byId('zFit').addEventListener('click',()=>{
  if(viz==='network'&&focusF)fitFocus();else fitAll();
  draw();});

/* Panel width: wider by default so the legends and sliders fit without clipping,
   and drag-resizable from its left border - same convention as the app's side
   nav (clamped range, double-click resets, width remembered). */
const side=byId('side');
const PANEL_MIN=280,PANEL_MAX=640,PANEL_DEF=348;
function setPanel(w,save){
  const px=Math.round(Math.max(PANEL_MIN,Math.min(PANEL_MAX,w)));
  side.style.width=px+'px';
  if(save){try{localStorage.setItem('ponder.explorerPanelWidth',String(px));}catch(e){}}
  resize();
}
(function(){
  let w=PANEL_DEF;
  try{const v=parseInt(localStorage.getItem('ponder.explorerPanelWidth')||'',10);if(v>0)w=v;}catch(e){}
  setPanel(w,false);
})();
(function(){
  const grip=byId('grip');
  let dragging=false;
  grip.addEventListener('mousedown',e=>{
    e.preventDefault();dragging=true;grip.classList.add('on');
    document.body.classList.add('resizing');});
  on(window,'mousemove',e=>{
    if(!dragging)return;
    // the panel is on the right, so its width grows as the pointer moves LEFT
    setPanel(side.getBoundingClientRect().right-e.clientX,false);});
  on(window,'mouseup',()=>{
    if(!dragging)return;
    dragging=false;grip.classList.remove('on');document.body.classList.remove('resizing');
    setPanel(side.getBoundingClientRect().width,true);});
  grip.addEventListener('dblclick',()=>setPanel(PANEL_DEF,true));
})();

/* ---------- Data view: release bars + current-release donuts ----------
   Drawn as inline SVG from DATA.census (the 35 quarterly releases). Stacking runs
   from the LEAST advanced category at the base, and every panel carries its own
   full set of release ticks and its own axis label - no shared axis. */
let dataMode='count',dataPanels={d_aop:true,d_ke:true,d_ker:true,status:true,alevel:true,klevel:true};
const SVGNS='http://www.w3.org/2000/svg';
function esc2(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
function niceTicks(max,n){
  // the loop must run PAST the maximum, not stop at the last tick below it -
  // otherwise the top tick sits under the tallest bar and the bars are clipped
  if(!(max>0))return [0,1];
  const raw=max/n,mag=Math.pow(10,Math.floor(Math.log10(raw)));
  const step=[1,2,2.5,5,10].map(m=>m*mag).find(s=>s>=raw)||10*mag;
  const out=[];for(let v=0;;v+=step){out.push(v);if(v>=max-1e-9)break;}
  return out;
}
function barPanel(g,cols){
  const R=DATA.census.releases,N=R.length;
  // A panel in a narrow column renders at a fraction of its box width, so the
  // type is enlarged in box units to keep the release ticks legible: at three
  // columns a 9.5-unit label would land near 3 px on screen.
  const k=cols>=3?2.3:(cols===2?1.6:1.25);
  const fs=(9.5*k),fsy=(10*k),fsa=(11*k);
  const W=940,H=320+(k-1)*120,PL=74*Math.max(1,k*0.9),PR=18,PT=18,PB=44*k;
  const iw=W-PL-PR,ih=H-PT-PB;
  const totals=R.map((_,i)=>g.series.reduce((s,x)=>s+x.v[i],0));
  const max=dataMode==='pct'?100:Math.max(...totals);
  const ticks=dataMode==='pct'?[0,25,50,75,100]:niceTicks(max,5);
  const top=ticks[ticks.length-1];
  const bw=iw/N*0.76,gap=iw/N;
  const y=v=>PT+ih-(v/top)*ih;
  let s='';
  ticks.forEach(t=>{s+='<line x1="'+PL+'" y1="'+y(t).toFixed(1)+'" x2="'+(W-PR)+'" y2="'+y(t).toFixed(1)+
    '" stroke="#e4e5e0" stroke-width="1"/><text x="'+(PL-8)+'" y="'+(y(t)+3.5).toFixed(1)+
    '" text-anchor="end" font-size="'+fsy.toFixed(1)+'" fill="#6b7178">'+(dataMode==='pct'?t+'%':t.toLocaleString())+'</text>';});
  R.forEach((rel,i)=>{
    const x=PL+gap*i+(gap-bw)/2;
    let acc=0;
    g.series.forEach(ser=>{
      const raw=ser.v[i],val=dataMode==='pct'?(totals[i]?100*raw/totals[i]:0):raw;
      if(val<=0){acc+=val;return;}
      const h=(val/top)*ih,yy=y(acc+val);
      const col=segColour(g,ser);
      // no native <title>: a browser tooltip beside the card was rejected before
      // The 1 px white outline is the NV-02 separator. On a white panel only
      // the boundaries BETWEEN stacked segments show, which is what two
      // adjacent rungs of one ramp need to read as two segments.
      s+='<rect class="bseg" x="'+x.toFixed(1)+'" y="'+yy.toFixed(1)+'" width="'+bw.toFixed(1)+
        '" height="'+Math.max(0.6,h).toFixed(1)+'" fill="'+col+'" stroke="'+
        BAR_SEGMENT_SEPARATOR.colour+'" stroke-width="'+BAR_SEGMENT_SEPARATOR.width+
        '" data-name="'+esc2(ser.name)+
        '" data-n="'+raw+'" data-total="'+totals[i]+'" data-col="'+col+'" data-done="'+
        (isDoneSeries(ser)?'1':'0')+'" data-rel="'+rel+'" data-ck="'+g.key+'|'+esc2(ser.name)+'"></rect>';
      acc+=val;});
    /* EXV-10. Every release, rotated, read '2018 01 29' thirty-five times. Now
       every fourth release (and the latest) carries a horizontal 'Jan 2018';
       the full date is in the hover card of each bar (data-rel). */
    if((i%4===0&&N-1-i>=3)||i===N-1){
      const m=/^(\d{4})\D(\d{2})/.exec(String(rel));
      const lab=m?['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][+m[2]-1]+' '+m[1]:rel;
      s+='<line x1="'+(x+bw/2).toFixed(1)+'" y1="'+(PT+ih)+'" x2="'+(x+bw/2).toFixed(1)+'" y2="'+(PT+ih+4)+'" stroke="#9aa0a6"/>'+
        '<text x="'+(x+bw/2).toFixed(1)+'" y="'+(PT+ih+8+fs*1.1).toFixed(1)+'" font-size="'+
        fs.toFixed(1)+'" fill="#6b7178" text-anchor="'+(i===N-1&&N>1?'end':(i===0?'start':'middle'))+'">'+lab+'</text>';}});
  s+='<line x1="'+PL+'" y1="'+(PT+ih)+'" x2="'+(W-PR)+'" y2="'+(PT+ih)+'" stroke="#9aa0a6" stroke-width="1"/>';
  s+='<text transform="translate('+(14*k).toFixed(0)+','+(PT+ih/2)+') rotate(-90)" text-anchor="middle" font-size="'+fsa.toFixed(1)+'" '+
    'fill="#3f464c" font-weight="600">'+esc2(dataMode==='pct'?'Share of '+g.unit+' (%)':g.unit+' (count)')+'</text>';
  const legend=g.series.slice().reverse().map(ser=>
    '<span class="dlg"><i style="background:'+segColour(g,ser)+'"></i>'+esc2(ser.name)+
    '<b>'+ser.v[ser.v.length-1].toLocaleString()+'</b></span>').join('');
  return '<div class="dpanel"><div class="dhead"><h4>'+esc2(g.title)+'</h4><div class="dleg">'+legend+'</div></div>'+
    '<svg viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="xMidYMid meet" role="img" aria-label="'+
    esc2(g.title)+' by release">'+s+'</svg></div>';
}
/* Donut geometry: centroid dot, leader line to an inflexion point outside the ring,
   then a horizontal elbow; labels anchored by side and nudged apart when they
   would collide. Two or three per row (see .dcols); the leader lines need the width. */
function donutFromCensus(g){
  const R=DATA.census.releases,i=R.length-1;
  return donut({title:g.title,unit:g.unit,note:'',ck:g.key,
    segs:g.series.slice().reverse().map(s=>({name:s.name,col:s.col,n:s.v[i]}))});
}
function donut(g){
  const segs=g.segs;
  const total=segs.reduce((a,b)=>a+b.n,0);
  /* EXV-02. The viewBox is 580 wide and the type 16/15 units. The cells that hold
     it are at least 480px (see .dcols), so the rendered scale is never below
     about 0.8 and the smallest label is about 12px; the panel scrolls sideways
     below that rather than shrinking the type. It was 620 wide with 15/14 type
     in a 3-up row of about 290px, which drew the labels at 7px. */
  const W=580,H=348,CX=290,CY=168,RO=104,RI=66,PAD=15,ELBOW=22,GAPA=0.018;
  const pt=(r,t)=>[CX+r*Math.cos(t),CY+r*Math.sin(t)];
  let a=-Math.PI/2,out=[];
  segs.forEach(s=>{
    if(s.n<=0)return;
    const a1=a+2*Math.PI*s.n/total;
    let st=a+GAPA/2,en=a1-GAPA/2;if(en<=st){st=a;en=a1;}
    const la=(en-st)>Math.PI?1:0,m=(st+en)/2;
    const [x0,y0]=pt(RO,st),[x1,y1]=pt(RO,en),[x2,y2]=pt(RI,en),[x3,y3]=pt(RI,st);
    out.push({...s,m,
      d:'M'+x0.toFixed(2)+' '+y0.toFixed(2)+'A'+RO+' '+RO+' 0 '+la+' 1 '+x1.toFixed(2)+' '+y1.toFixed(2)+
        'L'+x2.toFixed(2)+' '+y2.toFixed(2)+'A'+RI+' '+RI+' 0 '+la+' 0 '+x3.toFixed(2)+' '+y3.toFixed(2)+'Z',
      c:pt((RI+RO)/2,m),ip:pt(RO+PAD,m),right:pt(RO+PAD,m)[0]>CX});
    a=a1;});
  [true,false].forEach(side=>{
    const col=out.filter(s=>s.right===side).sort((p,q)=>p.ip[1]-q.ip[1]);
    for(let k=1;k<col.length;k++)
      if(col[k].ip[1]-col[k-1].ip[1]<40)col[k].ip[1]=col[k-1].ip[1]+40;});
  /* "Nothing declared" is hatched, not a flat grey: grey alone reads as a missing
     value, and the hatch survives greyscale and colour-vision deficiency. */
  let s='<defs><pattern id="pex-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="#fff"/><rect width="2.4" height="6" fill="'+DONUT.undeclared+'"/></pattern></defs>';
  out.forEach(o=>{
    const lx=o.ip[0]+(o.right?ELBOW:-ELBOW);
    s+='<path class="dseg" d="'+o.d+'" fill="'+(o.col===DONUT.undeclared?'url(#pex-hatch)':o.col)+'" data-name="'+esc2(o.name)+
      '" data-n="'+o.n+'" data-total="'+total+'" data-col="'+o.col+
      '" data-dx="'+(4*Math.cos(o.m)).toFixed(2)+'" data-dy="'+(4*Math.sin(o.m)).toFixed(2)+
      '" data-ck="'+(g.ck||'')+'|'+esc2(o.name)+'"></path>';
    s+='<circle cx="'+o.c[0].toFixed(1)+'" cy="'+o.c[1].toFixed(1)+'" r="2.4" fill="#fff" opacity=".85"/>';
    s+='<path d="M'+o.c[0].toFixed(1)+' '+o.c[1].toFixed(1)+'L'+o.ip[0].toFixed(1)+' '+o.ip[1].toFixed(1)+
      'L'+lx.toFixed(1)+' '+o.ip[1].toFixed(1)+'" fill="none" stroke="#6b7178" stroke-width="1"/>';
    const tx=lx+(o.right?4:-4),anc=o.right?'start':'end';
    s+='<text x="'+tx.toFixed(1)+'" y="'+(o.ip[1]-4).toFixed(1)+'" text-anchor="'+anc+
      '" font-size="16" fill="#1f2328">'+esc2(o.name)+'</text>';
    s+='<text x="'+tx.toFixed(1)+'" y="'+(o.ip[1]+14).toFixed(1)+'" text-anchor="'+anc+
      '" font-size="15" fill="#6b7178" font-weight="600">'+o.n.toLocaleString()+'  ('+
      (100*o.n/total).toFixed(1)+'%)</text>';});
  s+='<text class="dcn" x="'+CX+'" y="'+(CY-4)+'" text-anchor="middle" font-size="26" fill="#1f2328" font-weight="700">'+
    total.toLocaleString()+'</text>';
  s+='<text class="dcu" x="'+CX+'" y="'+(CY+14)+'" text-anchor="middle" font-size="14" fill="#6b7178">'+esc2(g.unit)+'</text>';
  return '<div class="dpanel"><div class="dhead"><h4>'+esc2(g.title)+'</h4>'+
    (g.note?'<div class="dleg">'+esc2(g.note)+'</div>':'')+'</div>'+
    '<svg viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="xMidYMid meet" role="img" aria-label="'+
    esc2(g.title)+'">'+s+'</svg></div>';
}

/* Hover cards on the donut segments: the arc lifts, the others fade, and the
   card explains what the segment means and what Ponder adds there. Text comes
   from DATA.cards, keyed by segment name. */
function segCard(name,n,total,col,rel,ck){
  // cards are keyed <group>|<segment>, so the key-event donut shows key-event
  // wording rather than borrowing the relationship text for the same label
  const c=DATA.cards&&(DATA.cards[ck]||DATA.cards[name]);
  return '<div class="dcard-h"><i style="background:'+col+'"></i><b>'+esc2(name)+'</b></div>'+
    '<div class="dcard-n">'+n.toLocaleString()+' of '+total.toLocaleString()+
    ' <span>&middot; '+(100*n/total).toFixed(1)+'%</span>'+(rel?' <span>&middot; '+rel+'</span>':'')+'</div>'+
    (c?'<p>'+esc2(c.what)+'</p>':'');
}
function cardFollow(card,e){
  const w=card.offsetWidth||320,h=card.offsetHeight||150;
  let x=e.clientX+16,y=e.clientY+16;
  if(x+w>window.innerWidth-12)x=Math.max(12,e.clientX-w-16);
  if(y+h>window.innerHeight-12)y=Math.max(12,e.clientY-h-16);
  card.style.left=x+'px';card.style.top=y+'px';
}
/* One hover behaviour for both figures: the hovered segment lifts, its siblings
   fade, and the card opens. On a donut the centre figure swaps to that segment
   and the arc nudges along its bisector; on a bar the segment keeps its place. */
function wireSegments(){
  const card=byId('dcard');
  qsa('#pex-dataview .dseg, #pex-dataview .bseg').forEach(p=>{
    const svg=p.ownerSVGElement||p.closest('svg');
    const isArc=p.classList.contains('dseg');
    p.addEventListener('mouseenter',()=>{
      svg.classList.add('dim');p.classList.add('lift');
      if(isArc&&p.dataset.dx)p.setAttribute('transform','translate('+p.dataset.dx+','+p.dataset.dy+')');
      if(isArc){
        const cn=svg.querySelector('.dcn'),cu=svg.querySelector('.dcu');
        if(cn){cn.dataset.was=cn.textContent;cn.textContent=(+p.dataset.n).toLocaleString();}
        if(cu){cu.dataset.was=cu.textContent;cu.textContent=p.dataset.name;}
      }
      card.innerHTML=segCard(p.dataset.name,+p.dataset.n,+p.dataset.total,p.dataset.col,p.dataset.rel,p.dataset.ck);
      card.classList.add('on');});
    p.addEventListener('mousemove',e=>cardFollow(card,e));
    p.addEventListener('mouseleave',()=>{
      svg.classList.remove('dim');p.classList.remove('lift');
      if(isArc){p.removeAttribute('transform');
        const cn=svg.querySelector('.dcn'),cu=svg.querySelector('.dcu');
        if(cn&&cn.dataset.was)cn.textContent=cn.dataset.was;
        if(cu&&cu.dataset.was)cu.textContent=cu.dataset.was;}
      card.classList.remove('on');});
  });
}
/* One column per entity, left to right AOP, KE, KER: the donut on top and that
   entity's release bars stacked beneath it. A single selected entity gets the
   full width; two or three share the row. */
const ENTITY_COLS=[
  {key:'aop',label:'AOP', donut:()=>donutFromCensus(census('alevel'))},
  {key:'ke', label:'KE',  donut:()=>donut({title:DATA.ke_donut.title,unit:DATA.ke_donut.unit,note:'',
                                           ck:'kelevel',segs:DATA.ke_donut.series.slice().reverse()})},
  {key:'ker',label:'KER', donut:()=>donutFromCensus(census('klevel'))},
];
function census(key){return DATA.census.groups.find(g=>g.key===key);}
function drawData(){
  const host=byId('dataview');
  // Donuts share one row, one column each, AOP -> KE -> KER. Every selected bar
  // panel then takes a FULL-WIDTH row of its own beneath them, whatever the
  // donut row happens to hold.
  const cols=ENTITY_COLS.filter(c=>dataPanels['d_'+c.key]);
  const bars=DATA.census.groups.filter(g=>dataPanels[g.key]);
  let html='';
  if(cols.length)
    html+='<div class="dcols">'+
      cols.map(c=>'<div class="dcol">'+c.donut()+'</div>').join('')+'</div>';
  html+=bars.map(g=>'<div class="dfull">'+barPanel(g,1)+'</div>').join('');
  host.innerHTML=html||'<div class="dempty">No panel selected.</div>';
  wireSegments();
}

qsa('#pex-dataMode button').forEach(b=>b.addEventListener('click',()=>{
  qsa('#pex-dataMode button').forEach(x=>x.classList.remove('active'));
  b.classList.add('active');dataMode=b.dataset.dm;drawData();}));
[['dpDaop','d_aop'],['dpDke','d_ke'],['dpDker','d_ker'],
 ['dpStatus','status'],['dpAlevel','alevel'],['dpKlevel','klevel']].forEach(function(p){
  byId(p[0]).addEventListener('change',function(e){dataPanels[p[1]]=e.target.checked;drawData();});});

/* ======================= guided story tour (app) =======================
   Drives the explorer's own functions - no second renderer. A beat sets the
   view (network or data), what is lit, where the camera sits and which card is
   open; the page dims around the stage so the lit part carries the eye. */
const TOUR={"title": "The AOP-Wiki, one relationship at a time", "subtitle": "Fifteen stops across 1,602 key events and 2,381 relationships, and the work of writing them. Release 2026-10-01.", "closing": "The AOP-Wiki has been written one AOP at a time, KER by KER, by the people who know the biology. Ponder offers them a first draft with the evidence attached, for whichever relationship they take up next.", "beats": [{"n": 1, "title": "The whole wiki on one screen", "body": "Every point is a key event, a measurable biological change. Every line is a key event relationship, the claim that one change leads to the next. The research community has assembled 1,602 key events and 2,381 relationships into 599 adverse outcome pathways as of the release of 1 October 2026.", "figure": "1,602 key events", "dwell": 27000, "stage": {"view": "network", "cam": "all", "hl": null}}, {"n": 2, "title": "One pathway carried all the way", "body": "AOP 478 follows deposition of energy to the occurrence of cataracts: ten key events, 22 relationships, all of them fully assessed. Across the release, 54 pathways are completely reported, and this is one. Only 42 of the 599 AOPs carry the OECD endorsement it holds.", "figure": "22 of 22 assessed", "dwell": 24900, "stage": {"view": "network", "cam": "fit", "hl": {"aop": 478}}}, {"n": 3, "title": "What one relationship must hold", "body": "KER 1977 takes deposition of energy to increased DNA strand breaks, adjacent, both at the molecular level. The biological case, the empirical evidence, the quantitative understanding, the uncertainties and the references are all written, both ratings High. Six AOPs cite it, four of them endorsed, so one careful piece of writing serves six pathways.", "figure": "High / High", "dwell": 28680, "stage": {"view": "network", "cam": "fit", "hl": {"ker": 1977}, "card": 1977}}, {"n": 4, "title": "Rating what the evidence supports", "body": "KER 1718 runs from cell injury or death to tissue resident cell activation, inside two endorsed AOPs. Its curators rated weight of evidence High and left quantitative understanding as Not Specified, meaning the retrieved evidence did not support a call. In endorsed AOPs, 17 relationships stand exactly there.", "figure": "17 in endorsed AOPs", "dwell": 26160, "stage": {"view": "network", "cam": "fit", "hl": {"ker": 1718}, "card": 1718}}, {"n": 5, "title": "Where a contribution lands next", "body": "KER 2548 starts from that same key event, deposition of energy, and reaches increased reactive oxygen species one level up. Four AOPs cite it and rate it High for both weight of evidence and quantitative understanding; its page is waiting for the written case. Deposition of energy starts 22 relationships across the wiki.", "figure": "Still to be written", "dwell": 28260, "stage": {"view": "network", "cam": "fit", "hl": {"ker": 2548}, "card": 2548}}, {"n": 6, "title": "What the whole map holds", "body": "Pulled back, the same shape repeats. Of 2,381 relationships, 392 carry a full assessment and 381 are partly reported; for 1,608 — two thirds, 67.5% — the written case is still ahead. Curators take on whole pathways, so the work still to be written follows the pathways rather than any one part of the wiki.", "figure": "67.5%", "dwell": 29100, "stage": {"view": "network", "cam": "all", "hl": null}}, {"n": 7, "title": "The body of completed work", "body": "Green marks the 392 relationships written through: biological case, empirical evidence and quantitative understanding set down, neither rating left as Not Specified. AOP 478's are all here, KER 1977 among them, and they lie scattered rather than in one corner.", "figure": "392 written through", "dwell": 22800, "stage": {"view": "network", "cam": "all", "hl": null, "lit": "full"}}, {"n": 8, "title": "Part of the case set down", "body": "In amber, 381 relationships where part of the case is set down and something is still open — KER 1718's quantitative understanding, left as Not Specified, among them. These stand closest to complete; they need the least new work.", "figure": "381 part written", "dwell": 22380, "stage": {"view": "network", "cam": "all", "hl": null, "lit": "partly"}}, {"n": 9, "title": "Rated, with the case to come", "body": "The pale red edges, 1,608 in all, are relationships their pathways recognise and rate, their written case still to come, as KER 2548's is. The charts that follow count the same three states pathway by pathway, in these same colours.", "figure": "1,608 still ahead", "dwell": 22800, "stage": {"view": "network", "cam": "all", "hl": null, "lit": "none"}}, {"n": 10, "title": "How far each pathway has come", "body": "The Data tab counts the same picture pathway by pathway. Of 599 AOPs, 54 have every relationship assessed and 169 have some; 262 have none assessed yet, and 114 have not yet declared their relationships. AOP 478 sits in the first group.", "figure": "54 of 599", "dwell": 23640, "stage": {"view": "data", "donuts": ["aop"]}}, {"n": 11, "title": "Describing the events themselves", "body": "The same count for key events: 570 of 1,602 are fully described and 79 partly reported, each description written by someone with the literature in hand. For 953 the description is still to come, and 134 events are not yet connected to a relationship.", "figure": "953 of 1,602", "dwell": 24480, "stage": {"view": "data", "donuts": ["ke"]}}, {"n": 12, "title": "Where the work concentrates", "body": "And relationship by relationship, where the weight-of-evidence for causality assessment call is made: 392 of 2,381 are fully assessed, 381 partly reported, and 1,608 are ready for a first draft. These are the links a pathway's mechanism rests on.", "figure": "1,608 ahead", "dwell": 22380, "stage": {"view": "data", "donuts": ["ker"]}}, {"n": 13, "title": "The limit is drafting capacity", "body": "Across 35 releases since 2018, relationships have grown from 1,054 to 2,381, about 153 a year, and full assessments from 152 to 392, or 27.7 a year. That is growth five times faster than full assessment, roughly 58 years of writing in the 1,608 ahead. The limit is drafting capacity, not expertise.", "figure": "~58 years", "dwell": 27840, "stage": {"view": "data", "donuts": [], "bars": ["alevel", "klevel"]}}, {"n": 14, "title": "What Ponder adds", "body": "Ponder works one relationship at a time: a literature query for its mechanism, Open Access full texts, supporting and contrary evidence anchored in verified quotes, a first draft of the sixteen topics with four rated with qualitative descriptors. The evidence base is bounded, not exhaustive, and the human curator decides what stands. While this step runs, the panel beside it is lit whole rather than segment by segment: the highlight marks the panel under discussion, not the share of work still open.", "figure": "16 topics, 4 rated", "dwell": 28680, "stage": {"view": "data", "donuts": [], "bars": ["alevel"], "lift": "last"}}, {"n": 15, "title": "Back to the people writing it", "body": "What a curator accepts is banked and reusable by others, and the output exports in AOP-Wiki order, so it returns where it came from. Ponder shortens the distance between the literature and a draft a curator can judge; the judgement remains theirs.", "figure": null, "dwell": 30000, "stage": {"view": "network", "cam": "all", "hl": null, "scrim": false, "spark": true}}]};
const KERBY={};DATA.ker.forEach(e=>KERBY[e.id]=e);
const AOPBY={};DATA.aop.forEach(a=>AOPBY[a.id]=a);
const RM=window.matchMedia&&window.matchMedia('(prefers-reduced-motion:reduce)').matches;
const sEl=byId('story');
const sNum=sEl.querySelector('.sn'),sKick=sEl.querySelector('.skick'),sFig=sEl.querySelector('.sfig'),
      sTit=sEl.querySelector('h4'),sBody=sEl.querySelector('.sbody'),sClose=sEl.querySelector('.sclose'),
      sPrev=sEl.querySelector('.sprev'),sPlay=sEl.querySelector('.splay'),sNext=sEl.querySelector('.snext'),
      sRestart=sEl.querySelector('.srestart'),
      sFill=sEl.querySelector('.sbar i');
let tour={on:false,i:0,playing:true,timer:null,anim:0,fanim:0,t0:0,left:0,saved:null};

function hlSet(h){
  if(!h)return null;
  if(h.aop){const a=AOPBY[h.aop];return{ke:new Set(a.kes||[]),ker:new Set(a.kr||[])};}
  const e=KERBY[h.ker];return{ke:new Set([e.u,e.d]),ker:new Set([e.id])};
}
function camAllTarget(){const z=zoom,x=panX,y=panY;fitAll();
  const t={z:zoom,px:panX,py:panY};zoom=z;panX=x;panY=y;return t;}
function fitSet(keSet,pad){
  const vis=pts.filter(p=>keSet.has(p.o.id));
  if(!vis.length)return null;
  const xs=vis.map(p=>p.x),ys=vis.map(p=>p.y);
  const cx=(Math.min.apply(null,xs)+Math.max.apply(null,xs))/2,
        cy=(Math.min.apply(null,ys)+Math.max.apply(null,ys))/2;
  const w=Math.max(40,Math.max.apply(null,xs)-Math.min.apply(null,xs)),
        h=Math.max(40,Math.max.apply(null,ys)-Math.min.apply(null,ys));
  const el=stage,W=el.clientWidth,H=el.clientHeight;
  if(!W||!H)return null;
  const z=Math.max(.15,Math.min(26,pad*Math.min(W/w,H/h)/space));
  return{z:z,px:-cx*z*space,py:-cy*z*space};
}
/* geometric on zoom, linear on pan - a straight lerp on zoom reads as a lurch */
function tweenCam(t,ms){
  cancelAnimationFrame(tour.anim);
  if(!t)return draw();
  if(RM||!ms){zoom=t.z;panX=t.px;panY=t.py;return draw();}
  const z0=zoom,x0=panX,y0=panY,k=t.z/z0,t0=performance.now();
  (function step(now){
    const u=Math.min(1,(now-t0)/ms),e=u<.5?2*u*u:1-Math.pow(-2*u+2,2)/2;
    zoom=z0*Math.pow(k,e);panX=x0+(t.px-x0)*e;panY=y0+(t.py-y0)*e;draw();
    if(u<1)tour.anim=requestAnimationFrame(step);
  })(performance.now());
}
function setPanels(donuts,bars){
  const map={aop:'d_aop',ke:'d_ke',ker:'d_ker'},ids={aop:'dpDaop',ke:'dpDke',ker:'dpDker'};
  ['aop','ke','ker'].forEach(function(k){
    const on=donuts.indexOf(k)>=0;dataPanels[map[k]]=on;byId(ids[k]).checked=on;});
  ['status','alevel','klevel'].forEach(function(k){
    const on=bars.indexOf(k)>=0;dataPanels[k]=on;
    byId('dp'+k.charAt(0).toUpperCase()+k.slice(1)).checked=on;});
  drawData();
}
/* Everything not written through - the yellow, red and grey segments of both
   charts - stays at full strength while the completed segment recedes. Which
   segment counts as completed is decided where the bars are drawn (NV-03),
   from the series' original colour, so the recolour moved no segment in or
   out of this set. */
function liftGaps(mode){
  const st=stage;
  const rel=DATA.census.releases,last=rel[rel.length-1];
  qsa('#pex-dataview svg').forEach(function(svg){
    svg.classList.toggle('dim',!!mode);
    svg.querySelectorAll('rect.bseg').forEach(function(r){
      const ok=!!mode&&r.dataset.done!=='1'&&(mode!=='last'||r.dataset.rel===last);
      r.classList.toggle('lift',ok);});
    zoomLast(svg,mode==='last');});
  helpCard(!!mode);
}
/* 'last' moves in on the newest column by narrowing the viewBox rather than
   scaling the element: the chart keeps its proportions, nothing is clipped, and
   the lit column sits in the middle of the panel. */
const ZOOM_LAST=1.55;
function zoomLast(svg,on){
  if(!svg.dataset.vb0){const a=svg.getAttribute('viewBox');if(!a)return;svg.dataset.vb0=a;}
  const vb=svg.dataset.vb0.trim().split(/\s+/).map(Number),W=vb[2],H=vb[3];
  if(!on||!W){svg.setAttribute('viewBox',svg.dataset.vb0);return;}
  let cx=W*0.95,x0=1e9,x1=-1e9;
  svg.querySelectorAll('rect.bseg.lift').forEach(function(r){
    const x=parseFloat(r.getAttribute('x')),w=parseFloat(r.getAttribute('width'));
    if(!isNaN(x)){if(x<x0)x0=x;if(x+w>x1)x1=x+w;}});
  if(x1>x0)cx=(x0+x1)/2;
  const ww=W/ZOOM_LAST;
  // keep the window inside the chart, so the frame holds plot rather than blank paper
  const x=Math.min(Math.max(0,cx-ww/2),Math.max(0,W-ww));
  svg.setAttribute('viewBox',x.toFixed(1)+' '+vb[1]+' '+ww.toFixed(1)+' '+H);
}
/* A small card beside the most recent bar, pointing at what is still open. */
function helpCard(on){
  const st=stage;
  let el=byId('helpCard');
  if(!el){el=document.createElement('div');el.id='pex-helpCard';
    el.innerHTML='<span>Ponder can help here</span><i></i>';st.appendChild(el);}
  if(!on){el.style.display='none';return;}
  const svg=qsa('#pex-dataview svg')[0];
  const lit=svg?svg.querySelectorAll('rect.bseg.lift'):[];
  if(!lit.length){el.style.display='none';return;}
  let best=null;
  lit.forEach(function(r){const b=r.getBoundingClientRect();
    if(!best||b.right>best.right||(b.right===best.right&&b.top<best.top))best=b;});
  const sb=st.getBoundingClientRect();
  el.style.display='block';
  const w=el.offsetWidth||190,h=el.offsetHeight||40;
  el.style.left=Math.max(8,Math.min(Math.max(8,sb.width-w-8),best.left-sb.left+best.width/2-w+14))+'px';
  el.style.top=Math.max(8,best.top-sb.top-h-14)+'px';
}
function applyStage(st,instant){
  const want=st.view||'network';
  if(viz!==want)qsa('#pex-vizSeg button[data-viz="'+want+'"]')[0].click();
  if(st.card){openKER(KERBY[st.card]);modal.classList.add('tourpos');}
  else{modal.classList.remove('on');modal.classList.remove('tourpos');}
  if(want!=='data')helpCard(false);
  if(want==='data'){storyHL=null;setPanels(st.donuts||[],st.bars||[]);liftGaps(st.lift||false);}
  else{
    storyHL=hlSet(st.hl);
    let tgt=st.cam==='all'?camAllTarget():fitSet(storyHL.ke,st.hl&&st.hl.ker?1.0:.62);
    /* a card open on the left half would otherwise sit on top of what is lit */
    if(tgt&&st.card)tgt.px+=stage.clientWidth*.18;
    tweenCam(tgt,instant?0:1000);
  }
  if(st.lit)setLit(st.lit);else clearLit();
  if(st.spark)startSpark();else stopSpark();
  root.classList.toggle('tour-on',st.scrim!==false);
}
/* One state at a time, in flat colour: its relationships carry the colour, every
   other edge stays grey, and the nodes drop back so the edges are the subject.
   Nothing animates here - the colour is static. */
function setLit(only){
  if(storyLit===only)return;
  storyLit=only;draw();
}
function clearLit(){
  if(!storyLit)return;
  storyLit=null;draw();
}
/* Closing beat: every relationship lights green once, centre outwards, then the
   map is left as it was. Each edge fires exactly once - no loop, no repeat. */
function startSpark(){
  if(sparkle)return;
  buildSpark();
  REVEALED=new Set();              // the map opens flat grey
  cancelAnimationFrame(tour.anim); // the beat's own camera move must not fight the sweep
  const tgt=camAllTarget();
  zoom=5;panX=0;panY=0;            // close in on the centre, where the sweep begins
  sparkle={t0:performance.now(),raf:0,tgt:tgt,z0:5,span:SPARK_MAX+SPARK_MS+40};
  if(RM){finishSpark();return;}    // no sweep without motion: straight to the fitted map
  (function loop(){
    if(!sparkle)return;
    const u=Math.min(1,(performance.now()-sparkle.t0)/sparkle.span),e=u*u*(3-2*u);
    // the camera pulls back over exactly the span of the sweep
    zoom=sparkle.z0*Math.pow(sparkle.tgt.z/sparkle.z0,e);
    panX=sparkle.tgt.px*e;panY=sparkle.tgt.py*e;
    draw();
    if(u>=1){finishSpark();return;}
    sparkle.raf=requestAnimationFrame(loop);
  })();
}
/* Every relationship has fired: the whole diagram comes back, unconnected key
   events included, on the fitted view. */
function finishSpark(){
  const t=sparkle&&sparkle.tgt;
  if(sparkle)cancelAnimationFrame(sparkle.raf);
  sparkle=null;
  if(t){zoom=t.z;panX=t.px;panY=t.py;}
  if(!REVEALED||RM){REVEALED=null;isoQ=null;draw();return;}
  // whatever no relationship could light now sparkles on its own, in random order
  const left=[];
  pts.forEach(function(p){if(!REVEALED.has(p.o.id))left.push(p.o.id);});
  if(!left.length){REVEALED=null;draw();return;}
  for(let i=left.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));
    const t=left[i];left[i]=left[j];left[j]=t;}
  const SPAN=3400,at={};
  left.forEach(function(id,i){at[id]=(i/Math.max(1,left.length-1))*SPAN+Math.random()*260;});
  isoQ={t0:performance.now(),at:at,span:SPAN+ISO_MS+320};
  (function iso(){
    if(!isoQ)return;
    draw();
    if(performance.now()-isoQ.t0>isoQ.span){isoQ=null;REVEALED=null;draw();return;}
    tour.fanim=requestAnimationFrame(iso);
  })();
}
function stopSpark(){
  if(!sparkle&&!REVEALED&&!isoQ)return;
  cancelAnimationFrame(tour.fanim);
  if(sparkle)cancelAnimationFrame(sparkle.raf);
  sparkle=null;REVEALED=null;isoQ=null;draw();
}
function paintCard(){
  const b=TOUR.beats[tour.i];
  sNum.textContent=b.n+' / '+TOUR.beats.length;
  sKick.textContent=tour.i===0?TOUR.title:'';sKick.style.display=tour.i===0?'block':'none';
  sFig.textContent=b.figure||'';sFig.style.display=b.figure?'block':'none';
  sTit.textContent=b.title;sBody.textContent=b.body;
  const last=tour.i===TOUR.beats.length-1;
  sClose.hidden=!last;sClose.textContent=last?TOUR.closing:'';
  sPrev.disabled=tour.i===0;sNext.textContent=last?'Finish':'Next';
}
function runBeat(instant){
  paintCard();applyStage(TOUR.beats[tour.i].stage,instant);arm(TOUR.beats[tour.i].dwell);
}
function arm(ms){
  clearTimeout(tour.timer);
  sFill.style.transition='none';sFill.style.width='0%';void sFill.offsetWidth;
  tour.left=ms;tour.t0=performance.now();
  if(!tour.playing)return;
  sFill.style.transition='width '+ms+'ms linear';sFill.style.width='100%';
  tour.timer=setTimeout(function(){
    if(tour.i<TOUR.beats.length-1)go(1);else{tour.playing=false;sPlay.textContent='Play';}
  },ms);
}
function go(d){
  const n=tour.i+d;
  if(n<0||n>=TOUR.beats.length)return endTour();
  tour.i=n;runBeat(false);
}
function pauseTour(){
  tour.playing=false;clearTimeout(tour.timer);
  const w=sFill.getBoundingClientRect().width,full=sFill.parentNode.getBoundingClientRect().width;
  sFill.style.transition='none';sFill.style.width=w+'px';
  tour.left=Math.max(0,tour.left-(performance.now()-tour.t0));
  sPlay.textContent='Play';
}
function resumeTour(){
  tour.playing=true;sPlay.textContent='Pause';
  const ms=tour.left>600?tour.left:TOUR.beats[tour.i].dwell;
  sFill.style.transition='width '+ms+'ms linear';sFill.style.width='100%';
  tour.t0=performance.now();
  tour.timer=setTimeout(function(){
    if(tour.i<TOUR.beats.length-1)go(1);else{tour.playing=false;sPlay.textContent='Play';}},ms);
}
function startTour(){
  if(tour.on)return;
  tour.saved={viz:viz,zoom:zoom,panX:panX,panY:panY,panels:Object.assign({},dataPanels)};
  tour.on=true;tour.i=0;tour.playing=true;sPlay.textContent='Pause';
  sEl.classList.add('on');runBeat(false);
}
function endTour(){
  if(!tour.on)return;
  clearTimeout(tour.timer);cancelAnimationFrame(tour.anim);
  tour.on=false;tour.playing=false;storyHL=null;clearLit();stopSpark();
  sEl.classList.remove('on');root.classList.remove('tour-on');helpCard(false);
  modal.classList.remove('on');modal.classList.remove('tourpos');
  const sv=tour.saved;
  if(sv){
    Object.keys(sv.panels).forEach(function(k){dataPanels[k]=sv.panels[k];});
    [['dpDaop','d_aop'],['dpDke','d_ke'],['dpDker','d_ker'],['dpStatus','status'],
     ['dpAlevel','alevel'],['dpKlevel','klevel']].forEach(function(p){
       byId(p[0]).checked=!!dataPanels[p[1]];});
    if(viz!==sv.viz)qsa('#pex-vizSeg button[data-viz="'+sv.viz+'"]')[0].click();
    if(viz==='data')drawData();else{fitAll();draw();}
  }
}
byId('playTour').addEventListener('click',startTour);
sNext.addEventListener('click',function(){tour.i===TOUR.beats.length-1?endTour():go(1);});
sPrev.addEventListener('click',function(){go(-1);});
sRestart.addEventListener('click',function(){
  clearLit();stopSpark();
  tour.i=0;tour.playing=true;sPlay.textContent='Pause';runBeat(false);});
sPlay.addEventListener('click',function(){tour.playing?pauseTour():resumeTour();});
sEl.querySelector('.sx').addEventListener('click',endTour);
on(window,'keydown',function(e){
  if(!tour.on)return;
  if(e.key==='ArrowRight'){e.preventDefault();tour.i===TOUR.beats.length-1?endTour():go(1);}
  else if(e.key==='ArrowLeft'){e.preventDefault();go(-1);}
  else if(e.key===' '){e.preventDefault();tour.playing?pauseTour():resumeTour();}
  else if(e.key==='Escape')endTour();
});
on(window,'resize',function(){if(tour.on&&viz==='network')runBeat(true);});


cleanups.push(function(){clearTimeout(tour.timer);cancelAnimationFrame(tour.anim);cancelAnimationFrame(tour.fanim);if(sparkle)cancelAnimationFrame(sparkle.raf);});

renderColourSelect();renderEdgeColourSelect();renderAxisSelects();build();resize();
/* The stage only reaches its final height after the surrounding page has been
   laid out. Sizing the canvas once at mount left it short, so most of the graph
   sat off-canvas and only the few nodes near y=0 were drawn. */
/* The observer has to be disconnected on unmount. It outlived the explorer
   otherwise: leaving the route empties `root`, the next layout change still
   fired this callback, and `resize()` wrote through `byId('s4')`, which is
   null once the markup is gone — a TypeError on every navigation away, and a
   live observer holding the detached stage for as long as the tab was open. */
if(typeof ResizeObserver!=='undefined'){
  const ro=new ResizeObserver(()=>resize());
  ro.observe(stage);
  cleanups.push(function(){ro.disconnect();});
}

  return function unmount() {
    bound.forEach(([t, ty, fn, o]) => t.removeEventListener(ty, fn, o))
    cleanups.forEach((f) => f())
    document.body.classList.remove('resizing')
    root.innerHTML = ''
  }
}
