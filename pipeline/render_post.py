#!/usr/bin/env python3
"""b.wylde post renderer. Turns a JSON spec into Instagram-ready JPGs (1080x1350, story 1080x1920).

Usage:  python3 render_post.py spec.json OUT_DIR
Spec:   {"slides":[{"template":"quote-plum","fields":{"eyebrow":"The pattern","headline":"Nothing about you is *broken*."}}]}

Rich text in headline-like fields: *word* becomes the Citron Instrument Serif italic word.
A final "." or "?" becomes the Citron period. Use \\n for a line break. No em dashes.
Headlines auto-wrap with text-wrap:balance, which helps but does not guarantee a clean
break: for any headline with more than one sentence, or a clause boundary past the
halfway point of the text, add an explicit \\n at that boundary so the break reads as
designed rather than wherever the browser happened to run out of room. Don't rely on
auto-wrap alone for multi-clause headlines.
Templates and their fields: see TEMPLATES below (or README.md).
"""
import sys, os, json, html, re, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
CHROMES = [os.environ.get("CHROME_PATH",""), "/opt/google/chrome/chrome", "/opt/pw-browsers/chromium", "/usr/bin/chromium", "/usr/bin/google-chrome"]

CSS = """
/* opener backgrounds for card templates: fields.bg = plum | bone | citron */
.on-bone .foot .mark .dot,.on-citron .foot .mark .dot,.on-bone .foot .dot,.on-citron .foot .dot{color:var(--plum)!important}
.pat .blockx{justify-content:center!important}
.pat .blockx .eyebrow{position:absolute;top:64px;left:68px}
#list .wrap{justify-content:center}
#define .wrap{justify-content:center} #define .ex{margin-top:80px!important}
.shp .bx.citron{background:var(--citron);color:var(--ink)} .shp .bx.citron .serif,.shp .bx.citron .dot{color:var(--plum)} .shp .bx.citron .eyebrow{color:var(--emerald)}

/* FERAL step strip: fields.feral = Feel|Examine|Release|Align|Live */
.feral{position:absolute;top:30px;left:0;right:0;display:flex;justify-content:center;align-items:center;gap:10px;z-index:20;font-family:var(--display)}
.feral .lab{font-weight:800;font-size:22px;letter-spacing:.14em;padding:12px 18px;border-radius:999px;background:rgba(14,20,17,.88);color:var(--citron)}
.feral .s{width:46px;height:46px;border-radius:999px;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:24px;background:rgba(14,20,17,.88);color:var(--bone)}
.feral .s.on{width:auto;padding:0 20px;background:var(--citron);color:var(--ink);font-size:22px;letter-spacing:.04em}
.on-plum .box.m{background:var(--ink)!important}
.on-plum{background:var(--plum)!important}
.on-bone{background:var(--bone)!important}
.on-citron{background:var(--citron)!important}
.on-bone>.wrap>h1,.on-citron>.wrap>h1,.on-bone>.pad h1,.on-citron>.pad h1,.on-bone #x,.on-bone>.wrap>.p,.on-citron>.wrap>.p,.on-bone .foot .mark,.on-citron .foot .mark,.on-bone .foot .count,.on-citron .foot .count{color:var(--ink)!important;opacity:1}
.on-bone>.wrap>.eyebrow,.on-citron>.wrap>.eyebrow,.on-bone>.pad .eyebrow,.on-citron>.pad .eyebrow,.on-bone>.wrap>.pos,.on-citron>.wrap>.pos{color:var(--plum)!important}
.on-bone>.wrap>h1 .serif,.on-citron>.wrap>h1 .serif,.on-bone>.pad h1 .serif,.on-citron>.pad h1 .serif,.on-bone>.wrap>h1 .dot,.on-citron>.wrap>h1 .dot,.on-bone>.pad h1 .dot,.on-citron>.pad h1 .dot{color:var(--plum)!important}
.on-plum>.wrap>.ex,.on-plum>.wrap>.p{color:var(--bone)}
.on-bone>.wrap>.ex,.on-citron>.wrap>.ex{color:var(--ink);border-color:var(--plum)}

@font-face{font-family:"Bricolage Grotesque";src:url("fonts/BricolageGrotesque.ttf");font-weight:200 800}
@font-face{font-family:"Space Grotesk";src:url("fonts/SpaceGrotesk.ttf");font-weight:300 700}
@font-face{font-family:"Instrument Serif";src:url("fonts/InstrumentSerif-Italic.ttf");font-style:italic}
:root{--ink:#0E1411;--ink2:#141c18;--deep:#02311F;--emerald:#046B45;--plum:#7A2E52;--citron:#C9E356;--bone:#EFEDE3;--soft:#dcdcd2;--muted:#aeb6ad;--faint:rgba(239,237,227,.12);--line:rgba(239,237,227,.09);
--card:linear-gradient(155deg,#0d4b33 0%,#02311F 78%);--cardplum:linear-gradient(155deg,#94406a 0%,#6a2747 80%);
--shadow:0 14px 34px -16px rgba(0,0,0,.75),0 2px 6px -2px rgba(0,0,0,.4);
--display:"Bricolage Grotesque",sans-serif;--body:"Space Grotesk",sans-serif;--serif:"Instrument Serif",serif}
*{box-sizing:border-box;margin:0}
body{background:#222;font-family:var(--body);color:var(--bone);-webkit-font-smoothing:antialiased}
.t{width:1080px;height:1350px;position:relative;overflow:hidden;background:var(--ink)}
.t.story{height:1920px}
.eyebrow{font-size:24px;letter-spacing:.12em;text-transform:uppercase;color:var(--citron);font-weight:600}
h1{font-family:var(--display);font-weight:800;letter-spacing:-.045em;line-height:1;font-variation-settings:"opsz" 96;text-wrap:balance}
.serif{font-family:var(--serif);font-style:italic;font-weight:400;letter-spacing:0;color:var(--citron);font-size:1.08em}
.dot{color:var(--citron)}
.mark{font-family:var(--display);font-weight:800;font-size:38px;letter-spacing:-.04em}
.pill{display:inline-flex;align-items:center;gap:12px;border-radius:999px;padding:26px 44px;font:600 32px/1 var(--body)}
.pill.primary{background:var(--citron);color:var(--ink);box-shadow:0 12px 28px -12px rgba(201,227,86,.6)}
.chip{display:inline-block;border:2px solid var(--faint);background:rgba(239,237,227,.04);border-radius:999px;padding:14px 26px;font:500 28px var(--body)}
.chip.on{background:var(--emerald);border-color:var(--emerald)}
.foot{position:absolute;left:84px;right:84px;bottom:64px;display:flex;justify-content:space-between;align-items:center}
.count{font-size:26px;color:var(--muted);font-weight:500}
.pad{position:absolute;left:84px;right:84px;top:100px}
.p{font-size:38px;line-height:1.42;color:var(--soft);text-wrap:pretty}
#cover h1{font-size:128px}
#cover .stack{position:absolute;left:84px;right:84px;top:330px}
#cover .card{position:absolute;left:84px;right:84px;bottom:190px;background:var(--card);border-radius:44px;padding:44px 48px;box-shadow:var(--shadow);display:flex;justify-content:space-between;align-items:center;gap:30px}
#cover .card p{font-family:var(--display);font-weight:700;font-size:40px;letter-spacing:-.03em;line-height:1.2;max-width:560px}
#body h1{font-size:92px}
#body .card{position:absolute;left:84px;right:84px;top:420px;bottom:190px;background:var(--bone);color:var(--ink);border-radius:44px;padding:56px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:26px}
#body .num{font-family:var(--display);font-weight:800;font-size:120px;letter-spacing:-.04em;color:var(--emerald);line-height:1}
#body .card .h3{font-family:var(--display);font-weight:700;font-size:54px;letter-spacing:-.03em;line-height:1.1}
#body .card .p{color:#2a2f2b;font-size:38px}
#quote-card .big{position:absolute;left:60px;right:60px;top:110px;bottom:150px;background:var(--cardplum);border-radius:64px;padding:76px 72px;box-shadow:var(--shadow);display:flex;flex-direction:column;justify-content:space-between}
#quote-card h1{font-size:132px;color:#fff;line-height:.98}
#quote-card .sig{display:flex;justify-content:space-between;align-items:center;color:#fff}
#announce .top{position:absolute;left:0;right:0;top:0;height:880px;background:var(--card);padding:100px 84px}
#announce h1{font-size:170px;margin-top:30px}
#announce .top .p{color:var(--bone);font-size:42px;margin-top:40px;max-width:820px}
#announce .strip{position:absolute;left:0;right:0;top:880px;height:150px;background:var(--citron);color:var(--ink);display:flex;align-items:center;padding:0 84px;font-family:var(--display);font-weight:700;font-size:40px;letter-spacing:-.02em}
#announce .bot{position:absolute;left:84px;right:84px;top:1090px;display:flex;flex-direction:column;gap:34px;align-items:flex-start}
#story .stack{position:absolute;left:84px;right:84px;top:520px}
#story h1{font-size:150px}
#story .chips{display:flex;flex-wrap:wrap;gap:14px;margin-top:56px}
#story .card{position:absolute;left:84px;right:84px;bottom:340px;background:var(--cardplum);border-radius:44px;padding:44px 48px;box-shadow:var(--shadow)}
#story .card p{font-family:var(--display);font-weight:700;font-size:46px;letter-spacing:-.03em;line-height:1.18;color:#fff}
#story .safe{position:absolute;left:84px;bottom:240px}
.q .wrap{position:absolute;left:84px;right:84px;top:120px;bottom:150px;display:flex;flex-direction:column;justify-content:space-between}
.q h1{font-size:136px;line-height:.98}
.q .by{display:flex;justify-content:space-between;align-items:center}
.q.plum{background:var(--plum)} .q.emerald{background:var(--emerald)} .q.bone{background:var(--bone);color:var(--ink)}
.q.bone .serif,.q.bone .dot,.q.bone .eyebrow{color:var(--emerald)}
.sign .wrap{justify-content:space-between}
.sign .mid{display:flex;flex-direction:column;gap:30px}
.sign .n{font-family:var(--serif);font-style:italic;font-size:170px;line-height:.9;color:var(--citron)}
.sign h1{font-size:88px;line-height:1.02}
.sign .p{font-size:42px;line-height:1.38;color:var(--bone);opacity:.92;max-width:900px}
.q.bone.sign .n{color:var(--emerald)} .q.bone.sign .p{color:#2a2f2b;opacity:1}
.i .wrap{position:absolute;left:84px;right:84px;top:120px;bottom:150px;display:flex;flex-direction:column}
.i.deep{background:var(--deep)}
#stat .num{font-family:var(--display);font-weight:800;font-size:380px;letter-spacing:-.06em;line-height:.9;color:var(--citron);margin-top:70px}
#stat .p{color:var(--bone);font-size:52px;line-height:1.25;font-family:var(--display);font-weight:700;letter-spacing:-.03em;margin-top:30px}
#stat .src{margin-top:auto;font-size:26px;color:var(--muted)}
#define h1{font-size:150px;margin-top:40px}
#define .pos{font-family:var(--serif);font-style:italic;font-size:54px;color:var(--citron);margin-top:18px}
#define .p{font-size:48px;line-height:1.35;color:var(--bone);margin-top:56px}
#define .ex{margin-top:auto;border-left:6px solid var(--citron);padding-left:28px;font-size:36px;color:var(--soft);line-height:1.4}
#myth .wrap{gap:28px;justify-content:center}
#myth .box{border-radius:44px;padding:52px 56px;box-shadow:var(--shadow)}
#myth .box.m{background:var(--cardplum)} #myth .box.r{background:var(--card)}
#myth .tag{font-size:24px;letter-spacing:.12em;text-transform:uppercase;font-weight:600;color:var(--citron)}
#myth h2{font-family:var(--display);font-weight:800;font-size:70px;letter-spacing:-.04em;line-height:1.04;margin-top:14px}
#list h1{font-size:96px;margin-top:26px}
#list .rows{margin-top:48px;display:flex;flex-direction:column;gap:20px}
#list .row{background:var(--ink2);border:2px solid var(--line);border-radius:36px;padding:34px 40px;display:flex;gap:30px;align-items:center}
#list .row:nth-child(1){background:var(--card);border:0}
#list .row:nth-child(3){background:var(--cardplum);border:0}
#list .n{font-family:var(--display);font-weight:800;font-size:72px;letter-spacing:-.04em;color:var(--citron);width:70px}
#list .t2{font-family:var(--display);font-weight:700;font-size:42px;letter-spacing:-.03em;line-height:1.15}
.blk .wrap{position:absolute;left:84px;right:84px;top:120px;bottom:150px;display:flex;flex-direction:column;justify-content:space-between;z-index:2}
.blk h1{font-size:128px;line-height:.98;max-width:900px}
.blk .by{display:flex;justify-content:space-between;align-items:center}
.blk .count{color:inherit;opacity:.8}
.blk .orb{position:absolute;border-radius:50%;background:var(--citron);z-index:1}
.blk.period .orb{width:540px;height:540px;right:-190px;top:-190px}
.blk.period.plum{background:var(--plum)} .blk.period.ink{background:var(--ink)} .blk.period.emerald{background:var(--emerald)} .blk.period.bone{background:var(--bone);color:var(--ink)}
.blk.period.bone .serif,.blk.period.bone .dot{color:var(--plum)} .blk.period.bone .eyebrow{color:var(--emerald)}
.blk.period.bone .orb{background:var(--plum)}
.blk.period .wrap h1{margin-top:auto;margin-bottom:70px}
.blk.cut .a{position:absolute;inset:0;clip-path:polygon(0 0,100% 0,100% 62%,0 80%);z-index:1}
.blk.cut .slash{position:absolute;left:0;top:0;width:1080px;height:1350px;z-index:1}
.blk.cut.plum{background:var(--ink)} .blk.cut.plum .a{background:var(--plum)}
.blk.cut.emerald{background:var(--ink)} .blk.cut.emerald .a{background:var(--emerald)}
.blk.cut.ink{background:var(--plum)} .blk.cut.ink .a{background:var(--ink)}
.blk.cut.bone{background:var(--emerald)} .blk.cut.bone .a{background:var(--bone)} .blk.cut.bone{color:var(--bone)}
.blk.cut.bone .wrap h1,.blk.cut.bone .wrap .eyebrow{color:var(--ink)} .blk.cut.bone .serif,.blk.cut.bone .dot{color:var(--plum)} .blk.cut.bone .eyebrow{color:var(--emerald)}
.blk.cut .wrap h1{margin-top:60px;max-width:900px}
.blk.cut .by{margin-top:auto}
.mir{background:var(--ink)}
.mir::after{content:"";position:absolute;inset:0;background-image:repeating-linear-gradient(0deg,rgba(255,255,255,.035) 0 1px,transparent 1px 4px),repeating-linear-gradient(90deg,rgba(0,0,0,.05) 0 1px,transparent 1px 5px);pointer-events:none}
.mir .in{position:absolute;left:96px;right:96px;top:150px;bottom:150px;display:flex;flex-direction:column;justify-content:center}
.mir h1{font-size:122px;line-height:1.03;letter-spacing:-.04em;font-weight:700}
.mir .by{position:absolute;left:96px;right:96px;bottom:70px;display:flex;justify-content:space-between;align-items:center}
.mir .by .count{font-size:26px;font-weight:500;opacity:.8}
.mir.bone .by .count,.mir.citron .by .count{color:var(--ink);opacity:.75}
.mir.bone{background-color:var(--bone);color:var(--ink)} .mir.bone .serif,.mir.bone .dot{color:var(--plum)}
.mir.citron{background-color:var(--citron);color:var(--ink)} .mir.citron .serif,.mir.citron .dot{color:var(--plum)}
.mir.plum{background-color:var(--plum);color:var(--bone)}
.mir.emerald{background-color:var(--emerald);color:var(--bone)}
.mir.ink{background-color:var(--ink);color:var(--bone)}

.pat{background:var(--ink)}
.pat.bgdeep{background:var(--deep)}
.pat::before{content:"";position:absolute;inset:0;background:repeating-linear-gradient(135deg,rgba(201,227,86,.30) 0 3px,transparent 3px 34px)}
.pat.bgdeep::before{background:repeating-linear-gradient(135deg,rgba(239,237,227,.22) 0 3px,transparent 3px 34px)}
.pat .blockx{position:absolute;left:60px;right:60px;top:90px;bottom:220px;display:flex;flex-direction:column;justify-content:space-between;padding:64px 68px 60px;border-top:14px solid var(--citron)}
.pat .blockx.plum{background:var(--plum);color:var(--bone)} .pat .blockx.emerald{background:var(--emerald);color:var(--bone)} .pat .blockx.bone{background:var(--bone);color:var(--ink)} .pat .blockx.ink{background:var(--ink);color:var(--bone)}
.pat .blockx.bone .serif,.pat .blockx.bone .dot{color:var(--plum)} .pat .blockx.bone .eyebrow{color:var(--emerald)}
.pat .blockx h1{font-size:122px;line-height:.99}
.pat .fx{position:absolute;left:60px;right:60px;bottom:72px;display:flex;justify-content:space-between;align-items:center}
.pat .fx .count{color:var(--bone);opacity:.85}

.shp{background:var(--ink)}
.shp .bgp{position:absolute;inset:0}
.shp .bx{position:absolute;left:70px;right:70px;top:50%;transform:translateY(-50%);padding:84px 80px}
.shp .bx h1{font-size:112px;line-height:1.0}
.shp .bx .eyebrow{margin-bottom:34px}
.shp .bx.plum{background:var(--plum);color:var(--bone)} .shp .bx.emerald{background:var(--emerald);color:var(--bone)} .shp .bx.bone{background:var(--bone);color:var(--ink)} .shp .bx.ink{background:var(--ink);color:var(--bone)}
.shp .bx.bone .serif,.shp .bx.bone .dot{color:var(--plum)} .shp .bx.bone .eyebrow{color:var(--emerald)}
.shp .bx.slant{clip-path:polygon(0 0,100% 7%,100% 100%,0 93%);padding:120px 80px}
.shp .bx.notch{clip-path:polygon(0 110px,110px 0,100% 0,100% calc(100% - 110px),calc(100% - 110px) 100%,0 100%)}
.shp .bx.arrow{clip-path:polygon(0 0,calc(100% - 120px) 0,100% 50%,calc(100% - 120px) 100%,0 100%);padding-right:170px;right:40px}
.shp .bx.steps{clip-path:polygon(0 0,72% 0,72% 14%,86% 14%,86% 28%,100% 28%,100% 100%,0 100%);padding-top:150px}
.shp .bx.trap{clip-path:polygon(0 0,100% 0,92% 100%,8% 100%);padding:100px 140px}
.shp .bx.back{overflow:visible;box-shadow:34px 34px 0 var(--citron)}
.shp .bx.slabs{background:none!important;padding:0 10px}
.shp .bx.slabs h1{line-height:1.3;font-size:104px}
.shp .bx.slabs .hl{background:var(--plum);color:var(--bone);padding:.02em .22em;box-decoration-break:clone;-webkit-box-decoration-break:clone}
.shp .fx{position:absolute;left:70px;right:70px;bottom:70px;display:flex;justify-content:space-between;align-items:center}
.shp .fx .mark,.shp .fx .count{background:var(--ink);padding:12px 18px;color:var(--bone)}
.shp .fx .count{opacity:1;font-size:26px}

/* cover variants: same arrow-opener content, different color and composition so profile grids vary */
.cv{background:var(--ink)}
.cv.plum{background:var(--plum)} .cv.emerald{background:var(--emerald)} .cv.bone{background:var(--bone)} .cv.citron{background:var(--citron)}
.cv.bone h1,.cv.citron h1{color:var(--ink)} .cv.bone .eyebrow{color:var(--emerald)} .cv.citron .eyebrow{color:var(--plum)}
#cover.cv .card{background:var(--ink);color:var(--bone)} #cover.cv .card p{color:var(--bone)}
.cv.bone .foot .count,.cv.citron .foot .count{color:var(--ink);opacity:.7} .cv.bone .foot .mark,.cv.citron .foot .mark{color:var(--ink)}
.cv.bone .serif{color:var(--plum)} .cv.citron .serif{color:var(--plum)}
.cv.citron .dot,.cv.bone .dot{color:var(--plum)}
.cvs{background:var(--ink)}
.cvs .field{position:absolute;left:0;right:0;top:0;height:930px;padding:100px 84px}
.cvs.plum .field{background:var(--plum)} .cvs.emerald .field{background:var(--emerald)} .cvs.bone .field{background:var(--bone);color:var(--ink)} .cvs.citron .field{background:var(--citron);color:var(--ink)}
.cvs .field h1{font-size:132px;margin-top:34px;line-height:.98}
.cvs.bone .field h1,.cvs.citron .field h1{color:var(--ink)}
.cvs.bone .eyebrow{color:var(--emerald)} .cvs.citron .eyebrow{color:var(--plum)}
.cvs.bone .serif,.cvs.citron .serif,.cvs.bone .dot,.cvs.citron .dot{color:var(--plum)}
.cvs .lower{position:absolute;left:84px;right:84px;top:990px;display:flex;flex-direction:column;gap:36px}
.cvs .lower p{font-family:var(--display);font-weight:700;font-size:42px;letter-spacing:-.03em;line-height:1.2;color:var(--bone)}
.cvs .lower .row{display:flex;justify-content:space-between;align-items:center}
.cvs .brk{position:absolute;left:0;top:930px;width:100%;height:14px;background:var(--citron)}
.cvs.citron .brk{background:var(--ink)}
/* ---- inspiration-round layouts: full-bleed type, whisper cards, story thread, paper grain ---- */
.fb{background:var(--bone);color:var(--ink)}
.fb.plum{background:var(--plum);color:var(--bone)} .fb.emerald{background:var(--emerald);color:var(--bone)} .fb.citron{background:var(--citron);color:var(--ink)} .fb.ink{background:var(--ink);color:var(--bone)}
.fb .in{position:absolute;left:84px;right:84px;top:130px;bottom:130px;display:flex;flex-direction:column;justify-content:center}
.fb h1{font-size:132px;line-height:1.04;letter-spacing:-.035em;font-weight:800;text-wrap:balance}
.fb .serif{color:var(--citron)} .fb.bone .serif,.fb.citron .serif{color:var(--plum)}
.fb .dot{color:var(--citron)} .fb.bone .dot,.fb.citron .dot{color:var(--plum)}
.fb .by{position:absolute;left:70px;right:70px;bottom:64px;display:flex;justify-content:space-between;align-items:center}
.fb .mark{font-size:30px} .fb .count{font-size:24px;letter-spacing:.06em;color:inherit;opacity:.75}
.wh{background:var(--ink);color:var(--bone)}
.wh.plum{background:var(--plum)} .wh.emerald{background:var(--emerald)} .wh.bone{background:var(--bone);color:var(--ink)} .wh.citron{background:var(--citron);color:var(--ink)}
.wh .in{position:absolute;left:100px;right:150px;top:130px;bottom:130px;display:flex;flex-direction:column;justify-content:center}
.wh h1{font-family:var(--serif);font-style:italic;font-weight:400;font-size:72px;line-height:1.28;letter-spacing:0;text-wrap:balance}
.wh .serif{font-size:1em;color:var(--citron)} .wh.bone .serif,.wh.citron .serif{color:var(--plum)}
.wh .dot{color:inherit}
.wh .by{position:absolute;left:100px;right:100px;bottom:84px;display:flex;justify-content:space-between;align-items:center;font:500 22px var(--body);letter-spacing:.32em;text-transform:uppercase;opacity:.7}
.th{background:var(--ink);color:var(--bone)}
.th.plum{background:var(--plum)} .th.emerald{background:var(--emerald)} .th.bone{background:var(--bone);color:var(--ink)} .th.citron{background:var(--citron);color:var(--ink)}
.th .in{position:absolute;left:90px;right:84px;top:130px;bottom:130px;display:flex;flex-direction:column;justify-content:center}
.th h1{font-family:var(--display);font-weight:600;font-size:78px;line-height:1.24;letter-spacing:-.015em;text-wrap:pretty}
.th .serif{color:var(--citron)} .th.bone .serif,.th.citron .serif{color:var(--plum)}
.th .dot{color:inherit}
.th .kicker{margin-top:46px;font-family:var(--display);font-weight:800;font-size:52px;line-height:1.14;letter-spacing:-.02em;text-wrap:balance;color:var(--citron)}
.th.bone .kicker,.th.citron .kicker{color:var(--plum)}
.th .by{position:absolute;left:90px;right:84px;bottom:70px;display:flex;justify-content:space-between;align-items:center}
.th .mark{font-size:32px} .th .count{font-size:26px;color:inherit;opacity:.75;font-weight:500}
.grain::after{content:"";position:absolute;inset:0;pointer-events:none;mix-blend-mode:overlay;opacity:.5;background-image:@@G1@@,@@G2@@;background-size:300px 300px,900px 900px}
"""

def rich(s):
    s = html.escape(s or "").replace("\\n", "\n")
    s = re.sub(r"\*(.+?)\*", r'<span class="serif">\1</span>', s)
    s = re.sub(r"([.?!])\s*$", lambda m: '<span class="dot">%s</span>' % m.group(1), s)
    return s.replace("\n", "<br>")

def plain(s): return html.escape(s or "").replace("\\n", "\n").replace("\n", "<br>")
MARK = 'b<span class="dot">.</span>wylde'
def foot(f, k="tag"): return f'<div class="foot"><span class="mark">{MARK}</span><span class="count">{plain(f.get(k,""))}</span></div>'

def t_cover(f): return f'<section class="t" id="cover"><div class="pad"><div class="eyebrow">{plain(f.get("eyebrow"))}</div></div><div class="stack"><h1 data-fit="380">{rich(f.get("headline"))}</h1></div><div class="card"><p>{plain(f.get("line"))}</p><span class="pill primary">{plain(f.get("cta","Swipe →"))}</span></div>{foot(f,"counter")}</section>'
def t_body(f): return f'<section class="t{(" on-"+f["bg"]) if f.get("bg") else ""}" id="body"><div class="pad"><div class="eyebrow">{plain(f.get("eyebrow"))}</div><h1 style="margin-top:26px" data-fit="250">{rich(f.get("headline"))}</h1></div><div class="card"><span class="num">{plain(f.get("number"))}</span><p class="h3">{plain(f.get("title"))}</p><p class="p">{plain(f.get("text"))}</p></div>{foot(f,"counter")}</section>'
def t_quote(color):
    def fn(f):
        cls = "t q " + color if color != "ink" else "t q"
        tagstyle = ' style="color:#2a2f2b"' if color == "bone" else (' style="color:#fff;opacity:.8"' if color in ("plum","emerald") else "")
        return f'<section class="{cls}" id="quote"><div class="wrap"><div class="eyebrow">{plain(f.get("eyebrow"))}</div><h1 data-fit="860">{rich(f.get("headline"))}</h1><div class="by"><span class="mark">{MARK}</span><span class="count"{tagstyle}>{plain(f.get("tag","Save this"))}</span></div></div></section>'
    return fn
def t_quote_card(f): return f'<section class="t" id="quote-card"><div class="big"><div class="eyebrow">{plain(f.get("eyebrow"))}</div><h1 data-fit="560">{rich(f.get("headline"))}</h1><div class="sig"><span class="mark">{MARK}</span><span class="pill primary" style="padding:22px 36px;font-size:28px">{plain(f.get("tag","Save this"))}</span></div></div></section>'
def t_announce(f): return f'<section class="t" id="announce"><div class="top"><div class="eyebrow">{plain(f.get("eyebrow"))}</div><h1 data-fit="330">{rich(f.get("headline"))}</h1><p class="p">{plain(f.get("text"))}</p></div><div class="strip">{plain(f.get("strip"))}</div><div class="bot"><span class="pill primary">{plain(f.get("button","Get the free app"))}</span><span class="mark">{MARK}</span></div></section>'
def t_story(f):
    chips = "".join('<span class="chip%s">%s</span>' % (" on" if i == 0 else "", plain(c)) for i, c in enumerate(f.get("chips", [])))
    return f'<section class="t story" id="story"><div class="stack"><div class="eyebrow">{plain(f.get("eyebrow"))}</div><h1 style="margin-top:28px" data-fit="560">{rich(f.get("headline"))}</h1><div class="chips">{chips}</div></div><div class="card"><p>{plain(f.get("text"))}</p></div><div class="safe"><span class="mark">{MARK}</span></div></section>'
def t_stat(f): return f'<section class="t i deep" id="stat"><div class="wrap"><div class="eyebrow">{plain(f.get("eyebrow","Did you know"))}</div><div class="num">{plain(f.get("number"))}</div><p class="p">{plain(f.get("text"))}</p><div class="src">{plain(f.get("source"))}</div></div>{foot(f)}</section>'
def t_define(f): return f'<section class="t i{(" on-"+f["bg"]) if f.get("bg") else ""}" id="define"><div class="wrap"><div class="eyebrow">{plain(f.get("eyebrow","Word of the day"))}</div><h1>{rich(f.get("term"))}</h1><div class="pos">{plain(f.get("pos"))}</div><p class="p">{plain(f.get("text"))}</p><div class="ex">{plain(f.get("example"))}</div></div>{foot(f)}</section>'
def t_myth(f): return f'<section class="t i{(" on-"+f["bg"]) if f.get("bg") else ""}" id="myth"><div class="wrap"><div class="box m"><div class="tag">Myth</div><h2 data-fit="330">{rich(f.get("myth"))}</h2></div><div class="box r"><div class="tag">Reality</div><h2 data-fit="330">{rich(f.get("reality"))}</h2></div></div>{foot(f)}</section>'
def t_list(f):
    rows = "".join(f'<div class="row"><span class="n">{i+1}</span><span class="t2">{plain(x)}</span></div>' for i, x in enumerate(f.get("items", [])[:3]))
    return f'<section class="t i" id="list"><div class="wrap"><div class="eyebrow">{plain(f.get("eyebrow","Three things"))}</div><h1 data-fit="300">{rich(f.get("headline"))}</h1><div class="rows">{rows}</div></div>{foot(f)}</section>'

def t_sign(color):
    def fn(f):
        cls = "t q sign " + color if color != "ink" else "t q sign"
        tagstyle = ' style="color:#2a2f2b"' if color == "bone" else (' style="color:#fff;opacity:.8"' if color in ("plum","emerald") else "")
        return f'<section class="{cls}" id="sign"><div class="wrap"><div class="eyebrow">{plain(f.get("eyebrow"))}</div><div class="mid"><div class="n">{plain(f.get("number"))}</div><h1 data-fit="330">{rich(f.get("headline"))}</h1><p class="p">{plain(f.get("text"))}</p></div><div class="by"><span class="mark">{MARK}</span><span class="count"{tagstyle}>{plain(f.get("tag","Swipe →"))}</span></div></div></section>'
    return fn


def t_period(color):
    def fn(f):
        return f'<section class="t blk period {color}" id="blk"><div class="orb"></div><div class="wrap"><div class="eyebrow">{plain(f.get("eyebrow"))}</div><h1 data-fit="640">{rich(f.get("headline"))}</h1><div class="by"><span class="mark">{MARK}</span><span class="count">{plain(f.get("tag","Save this"))}</span></div></div></section>'
    return fn
def t_cut(color):
    def fn(f):
        return f'<section class="t blk cut {color}" id="blk"><div class="a"></div><svg class="slash" viewBox="0 0 1080 1350"><line x1="-20" y1="1086" x2="1100" y2="778" stroke="#C9E356" stroke-width="16"/></svg><div class="wrap"><div class="eyebrow">{plain(f.get("eyebrow"))}</div><h1 data-fit="560">{rich(f.get("headline"))}</h1><div class="by"><span class="mark">{MARK}</span><span class="count">{plain(f.get("tag","Save this"))}</span></div></div></section>'
    return fn
def t_mir(color):
    def fn(f):
        return f'<section class="t mir {color}" id="mir"><div class="in"><h1 data-fit="900">{rich(f.get("headline"))}</h1></div><div class="by"><span class="mark">{MARK}</span><span class="count">{plain(f.get("tag","Save this"))}</span></div></section>'
    return fn

def t_pat(bg, block):
    def fn(f):
        cls = "t pat" + (" bgdeep" if bg=="deep" else "")
        return f'<section class="{cls}" id="pat"><div class="blockx {block}"><div class="eyebrow">{plain(f.get("eyebrow"))}</div><h1 data-fit="720">{rich(f.get("headline"))}</h1></div><div class="fx"><span class="mark">{MARK}</span><span class="count">{plain(f.get("tag","Save this"))}</span></div></section>'
    return fn

def _svg(t): 
    import urllib.parse
    return "url('data:image/svg+xml;utf8," + urllib.parse.quote(t) + "')"
SHP_BG = {
 "bands-ink": "repeating-linear-gradient(135deg,#0E1411 0 46px,#0a2a1e 46px 92px)",
 "chev-plum": "#7A2E52 " + _svg("<svg xmlns='http://www.w3.org/2000/svg' width='180' height='90'><path d='M0 60 L90 0 L180 60 L180 90 L90 30 L0 90Z' fill='#8d3a62'/></svg>"),
 "grid-deep": "#02311F " + _svg("<svg xmlns='http://www.w3.org/2000/svg' width='120' height='120'><path d='M0 0H120M0 0V120' stroke='#0a5a3b' stroke-width='5' fill='none'/></svg>"),
 "dia-emerald": "#046B45 " + _svg("<svg xmlns='http://www.w3.org/2000/svg' width='120' height='120'><path d='M60 6 L114 60 L60 114 L6 60Z' stroke='#02311F' stroke-width='6' fill='none'/></svg>"),
 "bars-bone": "repeating-linear-gradient(90deg,#EFEDE3 0 70px,#e2dfcf 70px 140px)",
 "bars-ink": "repeating-linear-gradient(90deg,#0E1411 0 64px,#0b3a28 64px 128px)",
 "stripes-plum": "repeating-linear-gradient(0deg,#7A2E52 0 54px,#8d3a62 54px 108px)",
}
def t_shp(f):
    bg = SHP_BG[f.get("bg","bands-ink")]
    shape = f.get("shape","slant"); block = f.get("block","plum")
    if shape == "slabs":
        words = rich(f.get("headline"))
        inner = f'<h1 data-fit="820"><span class="hl">{words}</span></h1>'
        eb = f'<div class="eyebrow" style="background:var(--ink);display:inline-block;padding:10px 16px">{plain(f.get("eyebrow"))}</div>'
        body = f'<div class="bx slabs">{eb}<div style="height:30px"></div>{inner}</div>'
    else:
        body = f'<div class="bx {block} {shape}"><div class="eyebrow">{plain(f.get("eyebrow"))}</div><h1 data-fit="700">{rich(f.get("headline"))}</h1></div>'
    return f'<section class="t shp" id="shp"><div class="bgp" style="background:{bg}"></div>{body}<div class="fx"><span class="mark">{MARK}</span><span class="count">{plain(f.get("tag","Save this"))}</span></div></section>'

def t_cover_c(color):
    def fn(f):
        return f'<section class="t cv {color}" id="cover"><div class="pad"><div class="eyebrow">{plain(f.get("eyebrow"))}</div></div><div class="stack"><h1 data-fit="380">{rich(f.get("headline"))}</h1></div><div class="card"><p>{plain(f.get("line"))}</p><span class="pill primary">{plain(f.get("cta","Swipe →"))}</span></div>{foot(f,"counter")}</section>'
    return fn
def t_cover_slab(color):
    def fn(f):
        return f'<section class="t cvs {color}" id="cover-slab"><div class="field"><div class="eyebrow">{plain(f.get("eyebrow"))}</div><h1 data-fit="640">{rich(f.get("headline"))}</h1></div><div class="brk"></div><div class="lower"><p>{plain(f.get("line"))}</p><div class="row"><span class="pill primary">{plain(f.get("cta","Swipe →"))}</span><span class="mark">{MARK}</span></div></div></section>'
    return fn

import urllib.parse as _up
_G1 = "<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 .5  0 0 0 0 .5  0 0 0 0 .5  0 0 0 1.1 -.1'/></filter><rect width='300' height='300' filter='url(#n)'/></svg>"
_G2 = "<svg xmlns='http://www.w3.org/2000/svg' width='900' height='900'><filter id='f'><feTurbulence type='fractalNoise' baseFrequency='.035' numOctaves='4' seed='7'/><feColorMatrix values='0 0 0 0 .5  0 0 0 0 .5  0 0 0 0 .5  0 0 0 .7 -.1'/></filter><rect width='900' height='900' filter='url(#f)'/></svg>"
def _grain_url(t): return "url(\"data:image/svg+xml;utf8," + _up.quote(t) + "\")"

def _sz(f): return ' style="font-size:%spx"' % f["size"] if f.get("size") else ""
def t_fb(color):
    def fn(f):
        return f'<section class="t fb {color}" id="fb"><div class="in"><h1 data-fit="1060"{_sz(f)}>{rich(f.get("headline"))}</h1></div><div class="by"><span class="mark">{MARK}</span><span class="count">{plain(f.get("tag",""))}</span></div></section>'
    return fn
def t_wh(color):
    def fn(f):
        return f'<section class="t wh {color}" id="wh"><div class="in"><h1 data-fit="720"{_sz(f)}>{rich(f.get("headline"))}</h1></div><div class="by"><span>b.wylde</span><span>{plain(f.get("tag",""))}</span></div></section>'
    return fn
def t_th(color):
    def fn(f):
        k = f.get("kicker")
        kick = f'<div class="kicker">{rich(k)}</div>' if k else ""
        fit = 760 if k else 920
        return f'<section class="t th {color}" id="th"><div class="in"><h1 data-fit="{fit}"{_sz(f)}>{rich(f.get("headline"))}</h1>{kick}</div><div class="by"><span class="mark">{MARK}</span><span class="count">{plain(f.get("tag",""))}</span></div></section>'
    return fn
TEMPLATES = {
  "full-plum": (t_fb("plum"), 1350), "whisper-plum": (t_wh("plum"), 1350), "thread-plum": (t_th("plum"), 1350),
  "full-emerald": (t_fb("emerald"), 1350), "whisper-emerald": (t_wh("emerald"), 1350), "thread-emerald": (t_th("emerald"), 1350),
  "full-bone": (t_fb("bone"), 1350), "whisper-bone": (t_wh("bone"), 1350), "thread-bone": (t_th("bone"), 1350),
  "full-citron": (t_fb("citron"), 1350), "whisper-citron": (t_wh("citron"), 1350), "thread-citron": (t_th("citron"), 1350),
  "full-ink": (t_fb("ink"), 1350), "whisper-ink": (t_wh("ink"), 1350), "thread-ink": (t_th("ink"), 1350),
  "shp": (t_shp, 1350),
  "line-plum": (t_pat("ink","plum"), 1350), "line-emerald": (t_pat("ink","emerald"), 1350), "line-bone": (t_pat("deep","bone"), 1350), "line-ink": (t_pat("deep","ink"), 1350),
  "mir-bone": (t_mir("bone"), 1350), "mir-citron": (t_mir("citron"), 1350), "mir-plum": (t_mir("plum"), 1350), "mir-emerald": (t_mir("emerald"), 1350), "mir-ink": (t_mir("ink"), 1350),
  "cover": (t_cover, 1350), "body": (t_body, 1350),
  "cover-plum": (t_cover_c("plum"), 1350), "slab-plum": (t_cover_slab("plum"), 1350),
  "cover-emerald": (t_cover_c("emerald"), 1350), "slab-emerald": (t_cover_slab("emerald"), 1350),
  "cover-bone": (t_cover_c("bone"), 1350), "slab-bone": (t_cover_slab("bone"), 1350),
  "cover-citron": (t_cover_c("citron"), 1350), "slab-citron": (t_cover_slab("citron"), 1350),
  "quote-ink": (t_quote("ink"), 1350), "quote-plum": (t_quote("plum"), 1350),
  "quote-emerald": (t_quote("emerald"), 1350), "quote-bone": (t_quote("bone"), 1350),
  "sign-ink": (t_sign("ink"), 1350), "sign-plum": (t_sign("plum"), 1350),
  "sign-emerald": (t_sign("emerald"), 1350), "sign-bone": (t_sign("bone"), 1350),
  "quote-card": (t_quote_card, 1350), "announce": (t_announce, 1350), "story": (t_story, 1920),
  "stat": (t_stat, 1350), "define": (t_define, 1350), "myth": (t_myth, 1350), "list": (t_list, 1350),
}

LETTER_CSS = '''
.fb .in{left:110px;right:110px}
.fb h1{font-size:94px;line-height:1.16;letter-spacing:-.012em;font-weight:700;text-align:center}
.fb .by{justify-content:center}
.fb .count{display:none}
.fb .mark{font-size:0}
.fb .mark::after{content:"@borntob.wylde";font-family:var(--serif);font-style:italic;font-size:32px;opacity:.85}
'''
VELVET_CSS = """
:root{--ink:#10201D;--plum:#711C43;--emerald:#1E3D38;--bone:#F7EEDF;--citron:#E3B845}
.fb.citron,.wh.citron,.th.citron{background:#10201D!important;color:#F7EEDF!important}
.fb.citron .serif,.fb.citron .dot,.wh.citron .serif,.th.citron .serif,.th.citron .kicker{color:#E3B845!important}
.fb.bone .dot{color:#C42672!important} .fb.bone,.wh.bone,.th.bone{color:#10201D}
section.t::before{content:"";position:absolute;inset:0;pointer-events:none;background:radial-gradient(120% 80% at 0% 0%,rgba(255,255,255,.05),transparent 55%);z-index:0}
.acc{position:absolute;left:0;right:0;top:0;height:14px;z-index:3}
.acc.jade{background:#22A86C} .acc.fuchsia{background:#C42672} .acc.orange{background:#DE6B30} .acc.gold{background:linear-gradient(135deg,#F4DC8A,#E3B845,#B8892A)}
"""


FILL_CSS = """
section.fill-jade.fill-jade.fill-jade{background:#22A86C!important;color:#10201D!important}
section.fill-orange.fill-orange.fill-orange{background:#DE6B30!important;color:#10201D!important}
section.fill-gold.fill-gold.fill-gold{background:linear-gradient(135deg,#F4DC8A,#E3B845 55%,#C99A33)!important;color:#10201D!important}
section.fill-fuchsia.fill-fuchsia.fill-fuchsia{background:#C42672!important;color:#F7EEDF!important}
section.fill-champagne.fill-champagne.fill-champagne{background:#F7EEDF!important;color:#10201D!important}
section.fill-jade.fill-jade.fill-jade *,section.fill-orange.fill-orange.fill-orange *,section.fill-gold.fill-gold.fill-gold *,section.fill-champagne.fill-champagne.fill-champagne *{color:#10201D!important;border-color:#10201D!important}
section.fill-fuchsia.fill-fuchsia.fill-fuchsia *{color:#F7EEDF!important;border-color:#F7EEDF!important}
section.fill-gold.fill-gold.fill-gold .serif,section.fill-champagne.fill-champagne.fill-champagne .serif,section.fill-gold.fill-gold.fill-gold .dot,section.fill-champagne.fill-champagne.fill-champagne .dot{color:#711C43!important}
section.fill-jade.fill-jade.fill-jade .serif,section.fill-orange.fill-orange.fill-orange .serif{color:#10201D!important}
section.fill-gold.fill-gold.fill-gold .kicker,section.fill-gold.fill-gold.fill-gold .kicker *,section.fill-champagne.fill-champagne.fill-champagne .kicker,section.fill-champagne.fill-champagne.fill-champagne .kicker *{color:#711C43!important}
"""

FIT_JS = """() => { // shrink any [data-fit] heading until it fits its max height (px)
  const out=[];
  document.querySelectorAll('[data-fit]').forEach(el=>{const max=+el.dataset.fit;let fs=parseFloat(getComputedStyle(el).fontSize);
    while(el.getBoundingClientRect().height>max && fs>40){fs-=4;el.style.fontSize=fs+'px';}
    out.push(Math.round(fs));});
  return out;}"""

def find_chrome():
    for c in CHROMES:
        if c and os.path.exists(c): return c
    return None

def feral_strip(step):
    out = ['<div class="feral"><span class="lab">FERAL™</span>']
    for w in ["Feel", "Examine", "Release", "Align", "Live"]:
        out.append(f'<span class="s on">{w[0]} · {w}</span>' if w == step else f'<span class="s">{w[0]}</span>')
    return "".join(out) + "</div>"

def main():
    from playwright.sync_api import sync_playwright
    from PIL import Image
    spec = json.load(open(sys.argv[1])); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    work = tempfile.mkdtemp(dir=HERE)  # keeps relative font paths working
    shutil.copytree(os.path.join(HERE, "fonts"), os.path.join(work, "fonts"))
    results = []
    with sync_playwright() as p:
        exe = find_chrome()
        b = p.chromium.launch(executable_path=exe, args=["--allow-file-access-from-files"]) if exe else p.chromium.launch(args=["--allow-file-access-from-files"])
        for i, s in enumerate(spec["slides"], 1):
            if s["template"] not in TEMPLATES:
                raise SystemExit(f"Slide {i}: template {s['template']!r} is retired or unknown (period-*, cut-* and pat-* were retired; use quote/sign/mir/shp/cover-*/slab-* templates)")
            fn, h = TEMPLATES[s["template"]]
            for bad in ("—", "–"):
                for v in json.dumps(s.get("fields", {}), ensure_ascii=False).split('"'):
                    if bad in v: raise SystemExit(f"Slide {i}: remove em/en dashes from copy: {v!r}")
            body_html = fn(s.get('fields', {}))
            if s.get('fields', {}).get('feral'):
                _cut = body_html.rfind('</section>')
                body_html = body_html[:_cut] + feral_strip(s['fields']['feral']) + body_html[_cut:]
            # Grain is off unless forced: Instagram/TikTok recompression turns the noise into blocky squares.
            if s.get('grain') == 'force' or s.get('fields', {}).get('grain') == 'force':
                body_html = body_html.replace('<section class="', '<section class="grain ', 1)
            if s.get('fill'):
                body_html = body_html.replace('<section class="', f'<section class="fill-{s["fill"]} ', 1)
            if spec.get('palette') == 'velvet' and s.get('accent'):
                _cut = body_html.rfind('</section>')
                body_html = body_html[:_cut] + f'<div class="acc {s["accent"]}"></div>' + body_html[_cut:]
            _css = CSS.replace('@@G1@@', _grain_url(_G1)).replace('@@G2@@', _grain_url(_G2)) + (VELVET_CSS if spec.get('palette') == 'velvet' else '') + (LETTER_CSS if spec.get('letter') else '') + FILL_CSS
            if s.get('h1'): _css += f"section h1{{font-size:{int(s['h1'])}px!important}}"
            page_html = f"<!doctype html><meta charset=utf-8><style>{_css}</style>{body_html}"
            hp = os.path.join(work, f"s{i}.html"); open(hp, "w").write(page_html)
            pg = b.new_page(viewport={"width": 1080, "height": h}, device_scale_factor=1)
            pg.goto(f"file://{hp}"); pg.wait_for_timeout(900); pg.evaluate("document.fonts.ready")
            sizes = pg.evaluate(FIT_JS)
            png = os.path.join(out, f"slide-{i}.png"); pg.locator("section").screenshot(path=png)
            jpg = os.path.join(out, f"slide-{i}.jpg"); Image.open(png).convert("RGB").save(jpg, "JPEG", quality=93)
            os.remove(png); pg.close(); results.append((jpg, sizes))
        b.close()
    shutil.rmtree(work)
    for j, sz in results: print(j, "headline sizes:", sz)

if __name__ == "__main__": main()
