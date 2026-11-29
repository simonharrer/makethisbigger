// Shared building blocks for the key visual and the demo video: the demo app that gets
// feedback, makethisbigger's widget, the cursor, and small icons.
window.SF = (() => {
  const icon = {
    pause: '<svg viewBox="0 0 12 12" fill="currentColor"><rect x="2" y="1.5" width="3" height="9" rx=".8"/><rect x="7" y="1.5" width="3" height="9" rx=".8"/></svg>',
    plane: '<svg viewBox="0 0 12 12" fill="currentColor"><path d="M11.3.7.9 4.6c-.5.2-.5.9 0 1.1l3.6 1.3 1.3 3.6c.2.5.9.5 1.1 0L11.3.7ZM5 6.6l3.6-3.2L5.6 7 5 6.6Z"/></svg>',
    trash: '<svg viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"><path d="M1.8 3.2h8.4M4.6 3V1.8h2.8V3M3 3.4l.5 6.6c0 .4.4.7.8.7h3.4c.4 0 .8-.3.8-.7L9 3.4M5 5.2v3.4M7 5.2v3.4"/></svg>',
    hourglass: '<svg viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 1.2h6M3 10.8h6M3.6 1.4c0 2.6 2.4 3 2.4 4.6S3.6 8 3.6 10.6M8.4 1.4c0 2.6-2.4 3-2.4 4.6s2.4 2 2.4 4.6"/></svg>',
    display: '<svg viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"><rect x="1.2" y="2" width="11.6" height="7.8" rx="1.4"/><path d="M5 12.2h4M7 9.8v2.4"/></svg>',
    timer: '<svg viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"><circle cx="7" cy="8" r="4.8"/><path d="M7 8V5.4M5.6 1.4h2.8"/></svg>',
    branch: '<svg viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"><circle cx="3.6" cy="2.8" r="1.5"/><circle cx="3.6" cy="11.2" r="1.5"/><circle cx="10.4" cy="4.6" r="1.5"/><path d="M3.6 4.3v5.4M10.4 6.1c0 2.4-6.8 1.2-6.8 3.6"/></svg>',
    rays: '<svg viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 6l1.9 6 1-2.3 2.3-1L6 6Z" fill="currentColor"/><path d="M6 1.2v1.6M2.6 2.6l1.1 1.1M1.2 6h1.6M2.6 9.4l1.1-1.1M9.4 2.6 8.3 3.7"/></svg>',
    mic: '<svg viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"><rect x="5" y="1.4" width="4" height="7" rx="2"/><path d="M3 6.8a4 4 0 0 0 8 0M7 10.8v2M5 12.8h4"/></svg>',
    eye: '<svg viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="1.2"><path d="M1 7s2.2-4 6-4 6 4 6 4-2.2 4-6 4-6-4-6-4Z"/><circle cx="7" cy="7" r="1.8"/></svg>',
    sparkles: '<svg viewBox="0 0 14 14" fill="currentColor"><path d="M5.6 1.6 6.8 5l3.4 1.2L6.8 7.4 5.6 10.8 4.4 7.4 1 6.2 4.4 5l1.2-3.4ZM10.8 8.4l.6 1.7 1.7.6-1.7.6-.6 1.7-.6-1.7-1.7-.6 1.7-.6.6-1.7ZM10.6.9l.5 1.3 1.3.5-1.3.5-.5 1.3-.5-1.3L8.8 2.7l1.3-.5.5-1.3Z"/></svg>',
    check: '<svg viewBox="0 0 12 12"><circle cx="6" cy="6" r="5.4" fill="#30d158"/><path d="m3.4 6.2 1.8 1.8 3.4-3.8" fill="none" stroke="#1c1c1e" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    clock: '<svg viewBox="0 0 12 12" fill="none" stroke="rgba(235,235,245,.6)" stroke-width="1.1" stroke-linecap="round"><circle cx="6" cy="6" r="4.8"/><path d="M6 3.4V6l1.8 1.2"/></svg>',
    power: '<svg viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"><path d="M7 1.4v5.2M3.6 3.4a5 5 0 1 0 6.8 0"/></svg>',
    download: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8 2v8M4.6 6.8 8 10.2l3.4-3.4M2.6 13.4h10.8"/></svg>',
    tick: '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"><path d="m5.5 12.5 4.4 4.4 8.6-9.6"/></svg>',
  };

  // macOS-style arrow; the tip sits at the element's top-left corner
  const cursor = '<svg viewBox="0 0 19 27"><path d="M1.5 1.5v19.6l4.7-4.2 3 7.4 3.1-1.3-3-7.2h6.4L1.5 1.5Z" fill="#111" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/></svg>';

  const rows = [
    ["#1042", "Mara Lindqvist", "Paid", "$1,240.00"],
    ["#1041", "Theo Banerjee", "Pending", "$86.50"],
    ["#1040", "Ines Oyelaran", "Paid", "$312.00"],
    ["#1039", "Jonas Whitfield", "Refunded", "$9.99"],
    ["#1038", "Priya Calloway", "Paid", "$2,075.40"],
  ];

  // The app the user gives feedback on. data-t marks the three things they point at.
  function screen() {
    const tr = rows.map(([id, who, st, amt], i) => `
      <div class="tr"><div class="id">${id}</div><div>${who}</div>
        <div><span class="badge ${st === "Paid" ? "paid" : ""}" ${st === "Paid" && i === 0 ? 'data-t="paid"' : ""}><i></i>${st}</span></div>
        <div class="amt" ${i === 2 ? 'data-t="amount"' : ""}><span>${amt}</span></div></div>`).join("");
    return `
      <div class="screen">
        <div class="browser">
          <div class="bar"><div class="dot"></div><div class="dot"></div><div class="dot"></div>
            <div class="url">localhost:3000/orders</div></div>
          <div class="app">
            <div class="side">
              <div class="brand"><b></b>Orchard</div>
              <div class="nav">Overview</div><div class="nav on">Orders</div><div class="nav">Customers</div>
              <div class="nav">Reports</div><div class="nav">Settings</div>
            </div>
            <div class="main">
              <div class="head">
                <div><h1>Orders</h1><div class="sub">This week · 128 orders</div></div>
                <div class="export" data-t="export">${icon.download}Export CSV</div>
              </div>
              <div class="cols">
                <div class="table">
                  <div class="tr h"><div>Order</div><div>Customer</div><div>Status</div><div class="amth"><span>Amount</span></div></div>
                  ${tr}
                </div>
                <div class="card"><div class="k">Revenue · this week</div><div class="v">$18,420</div>
                  <div class="bars"><i style="height:38%"></i><i style="height:55%"></i><i style="height:44%"></i><i style="height:70%"></i><i style="height:62%"></i><i style="height:84%"></i><i style="height:100%"></i></div></div>
              </div>
            </div>
          </div>
        </div>
      </div>`;
  }

  // makethisbigger's floating widget, laid out like the real one (340 x 314 pt)
  function widget() {
    const hist = [0, 1, 2, 3].map(i => `<div class="hist" data-h="${i}" style="top:${253 + 17 * i}px"></div>`).join("");
    return `
      <div class="widget rec">
        <div class="timer">0:00</div><div class="state">Recording</div>
        <div class="name"><img src="../icons/favicon.svg" alt="">/visual</div>
        <div class="btn b-rec">${icon.pause}Pause</div>
        <div class="btn b-send">${icon.plane}<span>Send</span></div>
        <div class="btn b-drop">${icon.trash}Discard</div>
        <div class="pick" style="left:12px;top:92px">${icon.display}Built-in Display <em>◆</em></div>
        <div class="pick" style="left:208px;top:92px">${icon.timer}Auto-send off <em>◆</em></div>
        <div class="pick" style="left:12px;top:120px">${icon.branch}New PR per batch (from main) <em>◆</em></div>
        <div class="pick" style="left:284px;top:120px">${icon.rays}</div>
        <div class="pick" style="left:310px;top:120px">${icon.eye}</div>
        <div class="pick" style="left:12px;top:148px">${icon.mic}MacBook Pro Microphone <em>◆</em></div>
        <div class="sep" style="top:178px"></div>
        <div class="stat"></div>
        <div class="msg">${icon.sparkles}<span></span></div>
        <div class="sep" style="top:228px"></div>
        <div class="hdr">SENT TO YOUR AGENT</div>
        ${hist}
        <div class="build">build 2026-11-29 14:02 · 8bcbd70</div>
        <div class="site">makethisbigger.com</div>
        <div class="power">${icon.power}</div>
      </div>`;
  }

  // the tool is called /visual (what one types in a coding agent to start it); its website is makethisbigger.com
  const mark = `<span class="mark"><span class="glyph">${cursor}</span>/visual</span>`;

  // Scale the fixed 1920x1080 stage to the window when opened in a browser.
  function fit(stage) {
    const apply = () => {
      const s = Math.min(innerWidth / 1920, innerHeight / 1080);
      stage.style.transform = `scale(${s})`;
      stage.style.left = `${(innerWidth - 1920 * s) / 2}px`;
      stage.style.top = `${(innerHeight - 1080 * s) / 2}px`;
      stage.dataset.scale = s;
    };
    apply();
    addEventListener("resize", apply);
  }

  // Centre of an element in stage coordinates.
  function at(stage, el, fx = 0.5, fy = 0.5) {
    const s = +stage.dataset.scale || 1, a = stage.getBoundingClientRect(), r = el.getBoundingClientRect();
    return { x: (r.left - a.left + r.width * fx) / s, y: (r.top - a.top + r.height * fy) / s };
  }

  return { icon, cursor, screen, widget, mark, fit, at };
})();
