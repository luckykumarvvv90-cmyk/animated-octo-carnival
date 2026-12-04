"""Shared dark "pro workspace" theme + page chrome for the Album Studio web app.

Every section (setup/storyboard/people/editor/export -- see `app.py`) renders its own
content HTML and hands it to `page_shell()`, which wraps it in the same workspace chrome:
a title bar, a workspace-tab bar (the five workflow steps, with icons), an options bar with
the page title, the scrolling content area, and a status bar. Layout follows the conventions
of professional editing software (Premiere Pro style): neutral dark grays, flat square-ish
panels with 1px borders, one blue accent, dense 12-13px type, and everything on a 4px grid.

Colours are CSS variables. The older variable names (--emerald, --royal, --brown ...) are kept
so every screen that still reads them picks up the new look automatically:
  --emerald = success/done, --royal = info/in-progress, --brown = warm secondary (amber),
  --danger = error. The primary action/selection colour is --accent (blue).

Navigation: the steps stay a guided order (Setup -> Storyboard -> People -> Spread Editor ->
Export); steps whose data the pipeline hasn't produced yet are locked via the `/status`
"ready" map. No external fonts or scripts are loaded (works offline).
"""

import html
import json

# The step order IS the workflow: Dashboard (setup + run pipeline) -> Storyboard -> People
# -> Spread Editor -> Export -- matching the pipeline's actual checkpoint order (spread
# planning finishes and pauses before face detection/people clustering does, per
# project_app.CHECKPOINTS), reordered 2026-09-01 per user request. Each entry: (href, short
# label, icon path, one-line purpose shown under the label on the step bar).
NAV_ITEMS = [
    ("/", "Setup",
     '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/>'
     '<rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
     "Choose photos & size, run the pipeline"),
    ("/storyboard/", "Storyboard",
     '<rect x="2" y="7" width="6" height="10" rx="1.2"/><rect x="9" y="7" width="6" height="10" rx="1.2"/>'
     '<rect x="16" y="7" width="6" height="10" rx="1.2"/>',
     "Review and reorder spreads"),
    ("/people/", "People",
     '<circle cx="9" cy="8" r="3.2"/><path d="M3.5 19c0-3 2.5-5 5.5-5s5.5 2 5.5 5"/>'
     '<circle cx="17" cy="9" r="2.6"/><path d="M15.5 14.2c2.6.3 4.5 2.1 4.5 4.8"/>',
     "Review and label who's who"),
    ("/editor/", "Spread Editor",
     '<rect x="3" y="3" width="18" height="18" rx="2"/>'
     '<path d="M3 15.5l4.7-4.7a1.5 1.5 0 0 1 2.1 0L14 15"/><circle cx="15.7" cy="8.3" r="1.6"/>',
     "Fine-tune individual spreads"),
    ("/export/", "Export",
     '<path d="M12 3v12"/><path d="M7 10l5 5 5-5"/><path d="M4 19h16"/>',
     "Save the finished album PDF"),
]

THEME_CSS = """
:root{
  --bg:#1a1a1a;
  --bg-elev:#232323;
  --bg-elev-2:#2c2c2c;
  --bg-input:#171717;
  --sidebar:#232323;
  --border:#3a3a3a;
  --border-soft:#2d2d2d;
  --text:#dcdcdc;
  --text-muted:#a6a6a6;
  --text-faint:#7e7e7e;
  --accent:#2d8ceb;
  --accent-strong:#4da3ff;
  --accent-soft:rgba(45,140,235,.18);
  --accent-ink:#ffffff;
  --emerald:#3fb27f;
  --emerald-strong:#58c995;
  --emerald-soft:rgba(63,178,127,.16);
  --emerald-ink:#08130e;
  --royal:#5aa2ff;
  --royal-soft:rgba(90,162,255,.16);
  --brown:#d9a441;
  --brown-soft:rgba(217,164,65,.16);
  --danger:#ef6b63;
  --danger-soft:rgba(239,107,99,.16);
  --radius:3px;
  --radius-lg:4px;
  --font:'Segoe UI Variable Text','Segoe UI',-apple-system,BlinkMacSystemFont,Inter,Roboto,'Helvetica Neue',Arial,sans-serif;
  --mono:ui-monospace,'Cascadia Mono',Consolas,Menlo,monospace;
  color-scheme:dark;
}
*{box-sizing:border-box;}
html,body{height:100%;}
body{margin:0;font-family:var(--font);font-size:13px;line-height:1.45;background:var(--bg);color:var(--text);
  -webkit-font-smoothing:antialiased;overflow:hidden;}
a{color:var(--accent-strong);text-decoration:none;} a:hover{color:#8cc4ff;}
h1,h2,h3,h4{font-family:var(--font);font-weight:600;margin:0;color:var(--text);}
h3{font-size:13px;} h4{font-size:12px;}
p{margin:0 0 8px;}
::selection{background:var(--accent-soft);}
:focus-visible{outline:1px solid var(--accent-strong);outline-offset:1px;}
*{scrollbar-width:thin;scrollbar-color:#4a4a4a transparent;}
::-webkit-scrollbar{width:10px;height:10px;} ::-webkit-scrollbar-thumb{background:#4a4a4a;border-radius:6px;border:2px solid var(--bg);}
::-webkit-scrollbar-thumb:hover{background:#5c5c5c;}

/* ---- workspace frame: title bar / tabs / options bar / content / status bar ---- */
.app{display:grid;grid-template-rows:36px 34px 40px minmax(0,1fr) 26px;height:100vh;min-width:0;}
.titlebar{display:flex;align-items:center;gap:12px;padding:0 12px;background:#141414;border-bottom:1px solid #000;}
.logo{width:20px;height:20px;border-radius:4px;background:#9999ff;color:#0b0b2a;display:flex;align-items:center;
  justify-content:center;font-size:11px;font-weight:800;letter-spacing:-.02em;flex:none;}
.brand-name{font-size:12.5px;font-weight:600;color:var(--text);}
.titlebar .sep{width:1px;height:14px;background:var(--border);flex:none;}
.brand-tag{font-size:12px;color:var(--text-faint);}
.tabs{display:flex;align-items:stretch;gap:0;padding:0 8px;background:var(--bg-elev);border-bottom:1px solid var(--border);
  overflow-x:auto;scrollbar-width:none;}
.tab{position:relative;display:inline-flex;align-items:center;gap:8px;height:34px;padding:0 14px;color:var(--text-muted);
  font-size:12px;font-weight:500;white-space:nowrap;border-right:1px solid var(--border-soft);}
.tab:first-child{border-left:1px solid var(--border-soft);}
.tab:hover{color:var(--text);background:var(--bg-elev-2);}
.tab .ico{opacity:.85;}
.tab-num{width:16px;height:16px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;flex:none;
  font-size:10px;font-weight:700;line-height:1;background:var(--bg-elev-2);color:var(--text-faint);border:1px solid var(--border);}
.tab.active{color:#fff;background:var(--bg);}
.tab.active::after{content:"";position:absolute;left:0;right:0;bottom:0;height:2px;background:var(--accent);}
.tab.active .tab-num{background:var(--accent);border-color:var(--accent);color:#fff;}
.tab.active .ico{opacity:1;color:var(--accent-strong);}
.tab.locked{opacity:.38;cursor:not-allowed;}
.tab.active.locked{opacity:1;cursor:default;}
.tab.locked:hover{background:transparent;color:var(--text-muted);}
.optionsbar{display:flex;align-items:center;gap:12px;padding:0 16px;background:var(--bg);border-bottom:1px solid var(--border-soft);min-width:0;}
.optionsbar h2{font-size:14px;font-weight:600;white-space:nowrap;}
.optionsbar .sub{font-size:12px;color:var(--text-faint);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.content{overflow:auto;padding:16px;display:flex;flex-direction:column;gap:12px;min-width:0;background:var(--bg);}
.content>*{flex-shrink:0;}
.statusbar{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:0 12px;background:#141414;
  border-top:1px solid #000;font-size:11.5px;color:var(--text-faint);}
.statusbar .group{display:flex;align-items:center;gap:12px;min-width:0;}
.status-pill{display:inline-flex;align-items:center;gap:6px;height:18px;padding:0 8px;border-radius:9px;background:var(--bg-elev-2);
  border:1px solid var(--border);font-size:11px;color:var(--text-muted);white-space:nowrap;}
.status-dot{width:7px;height:7px;border-radius:50%;flex:none;background:var(--text-faint);}
.status-dot.loading{background:var(--royal);animation:pulse 1.4s ease-in-out infinite;}
.status-dot.ready{background:var(--emerald);}
@keyframes pulse{0%,100%{opacity:1;}50%{opacity:.3;}}

/* ---- icons: one size, one stroke, always optically centred next to text ---- */
.ico{width:14px;height:14px;flex:none;display:block;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round;}

/* ---- controls ---- */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;height:28px;padding:0 12px;border-radius:var(--radius);
  font:500 12px/1 var(--font);border:1px solid var(--border);background:var(--bg-elev-2);color:var(--text);cursor:pointer;
  white-space:nowrap;text-decoration:none;user-select:none;}
.btn:hover{background:#363636;border-color:#4a4a4a;color:#fff;}
.btn:active{background:#2a2a2a;}
.btn svg{width:14px;height:14px;flex:none;}
.btn-sm{height:24px;padding:0 9px;font-size:11.5px;}
.btn-lg{height:36px;padding:0 20px;font-size:13px;gap:8px;}
.btn-lg .ico{width:16px;height:16px;}
.btn-primary{background:var(--accent);border-color:var(--accent);color:var(--accent-ink);}
.btn-primary:hover{background:var(--accent-strong);border-color:var(--accent-strong);color:#fff;}
.btn-outline{background:transparent;}
.btn-outline:hover{background:var(--bg-elev-2);}
.btn-danger{background:var(--danger-soft);border-color:rgba(239,107,99,.35);color:var(--danger);}
.btn-danger:hover{background:rgba(239,107,99,.26);border-color:var(--danger);color:#ff8c85;}
.btn[disabled],.btn.locked{opacity:.4;cursor:not-allowed;pointer-events:none;}
input[type=text],input[type=number],input[type=search],input:not([type]),select,textarea{font:12.5px/1.3 var(--font);height:28px;padding:0 8px;
  border:1px solid var(--border);border-radius:var(--radius);background:var(--bg-input);color:var(--text);}
textarea{height:auto;padding:6px 8px;}
input::placeholder,textarea::placeholder{color:var(--text-faint);}
input:focus,select:focus,textarea:focus{outline:none;border-color:var(--accent);box-shadow:0 0 0 1px var(--accent);}
input[type=checkbox],input[type=radio]{accent-color:var(--accent);}
hr{border:0;border-top:1px solid var(--border-soft);margin:12px 0;}
code,kbd{font-family:var(--mono);font-size:11.5px;background:var(--bg-input);border:1px solid var(--border-soft);border-radius:3px;padding:1px 5px;}

/* ---- panels ---- */
.card{background:var(--bg-elev);border:1px solid var(--border);border-radius:var(--radius-lg);}
.section-title{font-size:11px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--text-faint);}
.grid-fill{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px;}
.badge-dot{width:8px;height:8px;border-radius:50%;flex:none;}
.badge-dot.pending{background:var(--border);}
.badge-dot.running{background:var(--royal);animation:pulse 1.4s ease-in-out infinite;}
.badge-dot.done{background:var(--emerald);}
.badge-dot.failed{background:var(--danger);}
.hero{padding:16px 20px;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 24px;
  border-color:#2b4d73;background:linear-gradient(180deg,#25303d 0%,#232a33 100%);}
.hero-text{flex:1 1 360px;min-width:0;}
.hero-text h3{font-size:15px;margin-bottom:4px;}
.hero-text p{margin:0;color:var(--text-muted);font-size:12.5px;}
.hero-progress{flex:1 1 100%;}
.hero-progress-line{display:flex;justify-content:space-between;gap:12px;font-size:12px;color:var(--text-muted);margin-bottom:6px;}
.progress{height:6px;background:var(--bg-input);border-radius:3px;overflow:hidden;border:1px solid var(--border-soft);}
.progress>div{height:100%;width:0;background:var(--accent);transition:width .4s ease;}
.step-footer{display:flex;justify-content:space-between;align-items:center;padding-top:12px;border-top:1px solid var(--border-soft);}
@media (max-width: 880px){
  .optionsbar .sub{display:none;}
  .content{padding:12px;}
  .tab{padding:0 10px;}
}
"""


def _icon(path_markup: str) -> str:
    return f'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">{path_markup}</svg>'


def _stepbar_html(active_prefix: str) -> str:
    items = []
    for i, (href, label, icon, sub) in enumerate(NAV_ITEMS):
        active = "active" if href == active_prefix else ""
        # data-nav-href drives the readiness-lock script below -- step 1 ("/") has no
        # prerequisite and is never locked.
        items.append(
            f'<a class="tab {active}" href="{href}" data-nav-href="{href}" title="{html.escape(sub)}">'
            f'<span class="tab-num">{i + 1}</span>{_icon(icon)}'
            f'<span class="tab-label">{html.escape(label)}</span></a>'
        )
    return "".join(items)


def _step_footer_html(active_prefix: str) -> str:
    hrefs = [item[0] for item in NAV_ITEMS]
    if active_prefix not in hrefs:
        return ""
    idx = hrefs.index(active_prefix)
    back = (
        f'<a class="btn btn-outline" href="{hrefs[idx - 1]}">&larr; Back: {html.escape(NAV_ITEMS[idx - 1][1])}</a>'
        if idx > 0 else "<span></span>"
    )
    if idx < len(hrefs) - 1:
        next_href, next_label = hrefs[idx + 1], NAV_ITEMS[idx + 1][1]
        forward = (
            f'<a class="btn btn-primary" id="continueBtn" href="{next_href}" data-nav-href="{next_href}">'
            f'Continue: {html.escape(next_label)} &rarr;</a>'
        )
    else:
        forward = "<span></span>"
    return f'<div class="step-footer">{back}{forward}</div>'


def page_shell(active_prefix: str, title: str, subtitle: str, body_html: str,
               extra_head: str = "", extra_script: str = "") -> bytes:
    page = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>{html.escape(title)} &mdash; Album Studio</title>
<style>{THEME_CSS}</style>
{extra_head}
</head>
<body>
<div class="app">
  <header class="titlebar">
    <span class="logo">As</span><span class="brand-name">Album Studio</span><span class="sep"></span><span class="brand-tag">Local workspace</span>
  </header>
  <nav class="tabs">{_stepbar_html(active_prefix)}</nav>
  <div class="optionsbar"><h2>{html.escape(title)}</h2><span class="sub">{subtitle}</span></div>
  <main class="content">
{body_html}
{_step_footer_html(active_prefix)}
  </main>
  <footer class="statusbar">
    <div class="group"><span>All processing stays on this computer</span></div>
    <div class="group">
      <div class="status-pill" id="busyPill" style="display:none;"><span class="status-dot loading"></span><span id="busyPillText"></span></div>
      <button class="btn btn-danger btn-sm" id="globalStopBtn" style="display:none;">Stop &amp; Clear Project</button>
      <div class="status-pill" id="enginePill"><span class="status-dot" id="engineDot"></span><span id="engineText">AI engine: &hellip;</span></div>
    </div>
  </footer>
</div>
<script>
function pollEngine() {{
  fetch('/api/engine-status').then(r => r.json()).then(data => {{
    const dot = document.getElementById('engineDot');
    const text = document.getElementById('engineText');
    dot.className = 'status-dot ' + data.state;
    const label = {{idle: 'Idle', loading: 'Loading model\\u2026', ready: 'Ready'}}[data.state] || data.state;
    text.textContent = 'AI engine: ' + label;
  }}).catch(() => {{}});
}}
setInterval(pollEngine, 3000);
pollEngine();

const __ownPrefix = {json.dumps(active_prefix)};
let __ownWasReady = null;
function pollNavReady() {{
  fetch('/status').then(r => r.json()).then(data => {{
    if (data.ready) {{
      document.querySelectorAll('[data-nav-href]').forEach(a => {{
        const href = a.dataset.navHref;
        const ready = href === '/' || data.ready[href] !== false;
        a.classList.toggle('locked', !ready);
        if (!ready && !a.dataset.lockWired) {{
          a.dataset.lockWired = '1';
          a.addEventListener('click', (e) => {{
            if (a.classList.contains('locked')) {{
              e.preventDefault();
              alert('This screen isn\\'t ready yet -- run the earlier pipeline stages first.');
            }}
          }});
        }}
      }});
      // Reload the current screen once its own data becomes ready, so a stage
      // finishing while the user is already sitting on the screen it feeds
      // (e.g. Storyboard while Spread planning is still running) doesn't leave
      // stale/empty content behind until a manual reload. Reported 2026-09-02.
      if (__ownPrefix in data.ready) {{
        const nowReady = data.ready[__ownPrefix] !== false;
        if (__ownWasReady === null) {{
          __ownWasReady = nowReady;
        }} else if (nowReady && !__ownWasReady) {{
          __ownWasReady = nowReady;
          window.location.reload();
        }}
      }}
    }}

    // Any running pipeline stage is shown + stoppable from every screen, not just Setup,
    // per user request (2026-09-02): each stage now has its own Start/Pause button on its
    // own step screen, but Stop is always whole-project, so it stays global here.
    const pill = document.getElementById('busyPill');
    const pillText = document.getElementById('busyPillText');
    const stopBtn = document.getElementById('globalStopBtn');
    if (!pill || !stopBtn) return;
    if (data.any_running) {{
      pill.style.display = 'inline-flex';
      const runningKey = data.jobs ? Object.keys(data.jobs).find(k => data.jobs[k].running) : null;
      pillText.textContent = runningKey ? ('Running: ' + runningKey) : 'A stage is running\\u2026';
      stopBtn.style.display = 'inline-flex';
    }} else {{
      pill.style.display = 'none';
      stopBtn.style.display = 'none';
    }}
    if (!stopBtn.dataset.wired) {{
      stopBtn.dataset.wired = '1';
      stopBtn.addEventListener('click', () => {{
        if (!confirm('This will permanently DELETE the project database and all exports (photos on disk are untouched). Continue?')) return;
        stopBtn.disabled = true;
        fetch('/stop-project', {{method: 'POST'}}).then(() => location.reload()).catch(() => {{ stopBtn.disabled = false; }});
      }});
    }}
  }}).catch(() => {{}});
}}
setInterval(pollNavReady, 3000);
pollNavReady();
{extra_script}
</script>
</body></html>"""
    return page.encode("utf-8")
