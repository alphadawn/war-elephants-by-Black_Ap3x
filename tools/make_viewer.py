"""Emit art/viewer.html - an interactive 3D review page for the elephant.

Inlines the generated mesh, the howdah and the horse rig, so the page is a
single self-contained file with no data fetches.
"""

import base64
import json
import os

import elephant

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(os.path.dirname(HERE), "art")

NATURAL = {
    "torso": "#8d8880", "head": "#918c84", "trunk": "#87827a",
    "tusk_l": "#e9dfc6", "tusk_r": "#e9dfc6",
    "ear_l": "#847f78", "ear_r": "#847f78",
    "eye_l": "#241f1a", "eye_r": "#241f1a",
    "leg_fl": "#8a857d", "leg_fr": "#8a857d",
    "leg_rl": "#8a857d", "leg_rr": "#8a857d",
    "leg_fl_nail": "#cfc7b4", "leg_fr_nail": "#cfc7b4",
    "leg_rl_nail": "#cfc7b4", "leg_rr_nail": "#cfc7b4",
    "nail": "#cfc7b4",
    "tail": "#87827a", "tail_tuft": "#3a342c",
    "deck": "#7a5433", "rail": "#6d4a2c", "post": "#684628", "girth": "#513824",
}
PARTS_HUES = ["#d98a4a", "#4a9dd9", "#6fbf73", "#d95a5a", "#b07fd9",
              "#d9c14a", "#4ad9c1", "#d94a9d", "#7f9dd9", "#9dd94a"]


def hex_to_rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]


def colours(data, scheme):
    """Per-vertex RGB, either naturalistic or one hue per part."""
    parts = data["parts"]
    out = []
    for pi in data["partIndex"]:
        name = parts[pi]
        if scheme == "natural":
            c = NATURAL.get(name, "#8d8880")
        else:
            c = PARTS_HUES[pi % len(PARTS_HUES)]
        out.extend(round(v, 4) for v in hex_to_rgb(c))
    return out


def build_payload():
    with open(os.path.join(ART, "war_elephant.json"), encoding="utf-8") as f:
        ele = json.load(f)
    with open(os.path.join(ART, "elephant_howdah.json"), encoding="utf-8") as f:
        how = json.load(f)

    _, bones = elephant.load_bones()
    segs = []
    for name, b in sorted(bones.items(), key=lambda kv: kv[1]["index"]):
        if b["parent"]:
            segs.append({"a": [round(v, 4) for v in bones[b["parent"]]["pos"]],
                         "b": [round(v, 4) for v in b["pos"]],
                         "n": name, "i": b["index"]})

    for d in (ele, how):
        d["colorNatural"] = colours(d, "natural")
        d["colorParts"] = colours(d, "parts")

    # Keep the review page portable: the albedo is embedded rather than loaded
    # as a separate local file, which browsers often block from file:// URLs.
    hide_path = os.path.join(ART, "textures", "elephant_hide_albedo_v2.png")
    with open(hide_path, "rb") as f:
        hide = "data:image/png;base64," + base64.b64encode(f.read()).decode("ascii")

    seat = bones["horsespine2"]["pos"]
    return {"elephant": ele, "howdah": how, "bones": segs,
            "seat": [round(v, 4) for v in seat],
            "scale": elephant.ELEPHANT_SCALE, "hideTexture": hide}


def rig_rows():
    order = ["torso", "head", "trunk", "ear_l", "tusk_l",
             "leg_fl", "leg_rl", "tail"]
    label = {
        "torso": "Barrel, neck", "head": "Skull, face",
        "trunk": "Trunk", "ear_l": "Ears", "tusk_l": "Tusks, eyes",
        "leg_fl": "Front legs, toenails", "leg_rl": "Rear legs, toenails",
        "tail": "Tail, tuft",
    }
    rows = []
    for part in order:
        bl = elephant.PART_BONES[part]
        rows.append((label[part], bl))
    return rows


TEMPLATE = r"""<title>War Elephant</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Oswald:wght@300;500;600&family=Barlow:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap">
<style>
:root{
  --ground:#efeee9; --surface:#ffffff; --surface-2:#f6f4f0; --line:#dcd8d0;
  --ink:#191c21; --ink-dim:#6a7079; --accent:#a35c1f; --accent-soft:#f0e2d3;
  --ivory:#8a7952; --rig:#c8461f;
  --vp-hi:#e9e7e0; --vp-lo:#c6c3bb; --grid:#b4b0a6;
  --shadow:0 1px 2px rgba(25,28,33,.06),0 8px 24px rgba(25,28,33,.06);
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){
    --ground:#101317; --surface:#171b21; --surface-2:#1d222a; --line:#2b323c;
    --ink:#e6e9ed; --ink-dim:#939ba7; --accent:#d98a4a; --accent-soft:#2c2114;
    --ivory:#e8dcc4; --rig:#ff7043;
    --vp-hi:#242a33; --vp-lo:#0c0f13; --grid:#333b46;
    --shadow:0 1px 2px rgba(0,0,0,.4),0 10px 30px rgba(0,0,0,.35);
  }
}
:root[data-theme="dark"]{
  --ground:#101317; --surface:#171b21; --surface-2:#1d222a; --line:#2b323c;
  --ink:#e6e9ed; --ink-dim:#939ba7; --accent:#d98a4a; --accent-soft:#2c2114;
  --ivory:#e8dcc4; --rig:#ff7043;
  --vp-hi:#242a33; --vp-lo:#0c0f13; --grid:#333b46;
  --shadow:0 1px 2px rgba(0,0,0,.4),0 10px 30px rgba(0,0,0,.35);
}

*{box-sizing:border-box}
body{
  margin:0; background:var(--ground); color:var(--ink);
  font-family:Barlow,ui-sans-serif,system-ui,sans-serif;
  font-size:16px; line-height:1.6;
  -webkit-font-smoothing:antialiased;
}
.wrap{max-width:1180px; margin:0 auto; padding:0 28px}

/* ---------- masthead ---------- */
.masthead{
  display:flex; flex-wrap:wrap; align-items:flex-end; gap:32px;
  padding:56px 0 30px; border-bottom:1px solid var(--line);
}
.brand{flex:1 1 420px; min-width:0}
.eyebrow{
  font-family:'JetBrains Mono',ui-monospace,monospace;
  font-size:11px; letter-spacing:.13em; text-transform:uppercase;
  color:var(--accent); display:block; margin-bottom:14px;
}
h1{
  font-family:Oswald,'Barlow Condensed',sans-serif; font-weight:600;
  font-size:clamp(44px,7vw,76px); line-height:.94; letter-spacing:.005em;
  margin:0; text-wrap:balance; text-transform:uppercase;
}
.lede{
  margin:16px 0 0; max-width:62ch; color:var(--ink-dim); font-size:17px;
}
.meta{
  display:grid; grid-template-columns:repeat(3,auto); gap:0 34px;
  margin:0; flex:0 0 auto;
}
.meta div{border-top:2px solid var(--ink); padding-top:9px}
.meta dt{
  font-family:'JetBrains Mono',ui-monospace,monospace; font-size:10px;
  letter-spacing:.12em; text-transform:uppercase; color:var(--ink-dim);
}
.meta dd{
  margin:2px 0 0; font-family:Oswald,sans-serif; font-weight:500;
  font-size:27px; font-variant-numeric:tabular-nums; line-height:1.1;
}

/* ---------- viewport ---------- */
.stage{padding:26px 0 0}
.viewport{
  position:relative; border:1px solid var(--line); border-radius:3px;
  overflow:hidden; background:radial-gradient(120% 95% at 50% 12%,var(--vp-hi),var(--vp-lo));
  height:min(66vh,620px); min-height:400px; box-shadow:var(--shadow);
}
canvas{display:block; width:100%; height:100%; cursor:grab}
canvas.dragging{cursor:grabbing}
.hud{position:absolute; display:flex; gap:6px; flex-wrap:wrap; z-index:2}
.hud-tl{top:14px; left:14px}
.hud-tr{top:14px; right:14px; max-width:min(52%,340px); justify-content:flex-end}
.hud-bl{bottom:14px; left:14px; align-items:center}
button{
  font-family:'JetBrains Mono',ui-monospace,monospace; font-size:10.5px;
  letter-spacing:.09em; text-transform:uppercase; font-weight:500;
  color:var(--ink); background:color-mix(in srgb,var(--surface) 84%,transparent);
  border:1px solid var(--line); border-radius:2px;
  padding:7px 11px; cursor:pointer; backdrop-filter:blur(8px);
  transition:border-color .15s,color .15s,background .15s;
}
button:hover{border-color:var(--accent); color:var(--accent)}
button:focus-visible{outline:2px solid var(--accent); outline-offset:2px}
button[aria-pressed="true"]{
  background:var(--accent); border-color:var(--accent); color:var(--ground);
}
.readout{
  font-family:'JetBrains Mono',ui-monospace,monospace; font-size:10.5px;
  letter-spacing:.06em; color:var(--ink-dim);
  background:color-mix(in srgb,var(--surface) 80%,transparent);
  border:1px solid var(--line); border-radius:2px; padding:7px 11px;
  backdrop-filter:blur(8px);
}
.readout b{color:var(--ink); font-weight:500}

/* ---------- sections ---------- */
section.block{padding:64px 0 0}
h2{
  font-family:Oswald,sans-serif; font-weight:500; text-transform:uppercase;
  letter-spacing:.05em; font-size:20px; margin:0 0 6px;
}
.sub{color:var(--ink-dim); margin:0 0 24px; max-width:66ch}

.cards{display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:14px}
.card{
  background:var(--surface); border:1px solid var(--line); border-radius:3px;
  padding:20px; box-shadow:var(--shadow);
}
.card h3{
  margin:0 0 12px; font-family:'JetBrains Mono',ui-monospace,monospace;
  font-size:10px; letter-spacing:.13em; text-transform:uppercase;
  color:var(--ink-dim); font-weight:500;
}
.pair{display:flex; align-items:baseline; justify-content:space-between; gap:12px;
  padding:6px 0; border-top:1px solid var(--line)}
.pair:first-of-type{border-top:0; padding-top:0}
.pair span{font-size:13.5px; color:var(--ink-dim)}
.pair b{font-family:'JetBrains Mono',ui-monospace,monospace; font-size:14px;
  font-weight:500; font-variant-numeric:tabular-nums}
.hi{color:var(--accent)}

.tablewrap{overflow-x:auto; border:1px solid var(--line); border-radius:3px;
  background:var(--surface); box-shadow:var(--shadow)}
table{border-collapse:collapse; width:100%; min-width:560px}
th,td{text-align:left; padding:11px 18px; border-bottom:1px solid var(--line);
  vertical-align:top}
th{
  font-family:'JetBrains Mono',ui-monospace,monospace; font-size:10px;
  letter-spacing:.12em; text-transform:uppercase; color:var(--ink-dim);
  font-weight:500; background:var(--surface-2);
}
tr:last-child td{border-bottom:0}
td.part{font-weight:600; white-space:nowrap}
code{
  font-family:'JetBrains Mono',ui-monospace,monospace; font-size:11.5px;
  background:var(--surface-2); border:1px solid var(--line); border-radius:2px;
  padding:1.5px 5px; color:var(--ivory); white-space:nowrap;
  display:inline-block; margin:1.5px 3px 1.5px 0;
}

ul.notes{list-style:none; padding:0; margin:0; display:grid; gap:2px}
ul.notes li{
  background:var(--surface); border:1px solid var(--line); border-radius:3px;
  padding:16px 20px; display:grid; grid-template-columns:132px 1fr; gap:20px;
}
ul.notes b{
  font-family:'JetBrains Mono',ui-monospace,monospace; font-size:10px;
  letter-spacing:.11em; text-transform:uppercase; color:var(--accent);
  font-weight:500; padding-top:3px;
}
footer{
  margin-top:64px; padding:22px 0 44px; border-top:1px solid var(--line);
  color:var(--ink-dim); font-size:13px;
  display:flex; justify-content:space-between; gap:16px; flex-wrap:wrap;
}
.fallback{
  position:absolute; inset:0; display:none; place-items:center; text-align:center;
  padding:30px; color:var(--ink-dim); font-size:14px;
}
@media (max-width:720px){
  .masthead{padding-top:40px}
  .meta{grid-template-columns:repeat(3,1fr); gap:0 18px; width:100%}
  ul.notes li{grid-template-columns:1fr; gap:6px}
  .hud-tr{max-width:60%}
}
@media (prefers-reduced-motion:reduce){*{animation:none!important; transition:none!important}}
</style>

<div class="wrap">
  <header class="masthead">
    <div class="brand">
      <span class="eyebrow">Mount &amp; Blade II: Bannerlord &middot; WarElephants</span>
      <h1>War Elephant</h1>
      <p class="lede">A rideable Asian war elephant, generated from ~30 proportion
      numbers and skinned onto Bannerlord's own <code>horse_skeleton</code> so the
      stock riding animations drive it. Drag to inspect.</p>
    </div>
    <dl class="meta">
      <div><dt>Triangles</dt><dd>__TRIS__</dd></div>
      <div><dt>Bones</dt><dd>32</dd></div>
      <div><dt>In game</dt><dd>__HEIGHT__ m</dd></div>
    </dl>
  </header>

  <section class="stage">
    <div class="viewport">
      <canvas id="cv"></canvas>
      <div class="fallback" id="fallback">
        Couldn't load the 3D library.<br>The renders in <b>art/preview.png</b> show the same model.
      </div>
      <div class="hud hud-tl">
        <button data-view="34" aria-pressed="true">3/4</button>
        <button data-view="side" aria-pressed="false">Side</button>
        <button data-view="front" aria-pressed="false">Front</button>
        <button data-view="top" aria-pressed="false">Top</button>
      </div>
      <div class="hud hud-tr">
        <button id="bScale" aria-pressed="true">In-game 1.45&times;</button>
        <button id="bHuman" aria-pressed="true">Rider 1.75 m</button>
        <button id="bHowdah" aria-pressed="false">Howdah</button>
        <button id="bRig" aria-pressed="false">Rig</button>
        <button id="bParts" aria-pressed="false">Parts</button>
        <button id="bWire" aria-pressed="false">Wire</button>
      </div>
      <div class="hud hud-bl">
        <span class="readout" id="readout">Shoulder <b>2.20 m</b> &middot; drag to orbit</span>
      </div>
    </div>
  </section>

  <section class="block">
    <h2>Sizing</h2>
    <p class="sub">The rider is seated at the <code>horsespine2</code> bone. Model a
    2.9&nbsp;m elephant around the rig directly and the rider ends up inside its
    ribcage &mdash; so the mesh is authored at horse size, then the whole rig is scaled
    up uniformly, which moves bones, mesh, seat and stride together.</p>
    <div class="cards">
      <div class="card">
        <h3>As authored</h3>
        <div class="pair"><span>Back / saddle line</span><b>1.52 m</b></div>
        <div class="pair"><span>Nose to rump</span><b>3.06 m</b></div>
        <div class="pair"><span>Width</span><b>0.90 m</b></div>
        <div class="pair"><span>Matches</span><b>a horse</b></div>
      </div>
      <div class="card">
        <h3>In game at 1.45&times;</h3>
        <div class="pair"><span>Shoulder</span><b class="hi">2.20 m</b></div>
        <div class="pair"><span>Crown</span><b class="hi">2.88 m</b></div>
        <div class="pair"><span>Length</span><b class="hi">4.43 m</b></div>
        <div class="pair"><span>Width</span><b class="hi">1.30 m</b></div>
      </div>
      <div class="card">
        <h3>Mesh</h3>
        <div class="pair"><span>Vertices</span><b>7,305</b></div>
        <div class="pair"><span>Triangles</span><b>12,732</b></div>
        <div class="pair"><span>Howdah tris</span><b>976</b></div>
        <div class="pair"><span>Skin clusters</span><b>32</b></div>
      </div>
      <div class="card">
        <h3>Combat</h3>
        <div class="pair"><span>Charge damage</span><b>60</b></div>
        <div class="pair"><span>Speed</span><b>34</b></div>
        <div class="pair"><span>Manoeuvre</span><b>16</b></div>
        <div class="pair"><span>Hit points</span><b>900</b></div>
      </div>
    </div>
  </section>

  <section class="block">
    <h2>Bone binding</h2>
    <p class="sub">Each span of the mesh is allowed to bind only to the bones listed
    here, which is what stops the belly from being dragged around by a leg bone and
    keeps the trunk following the head rather than the neck.</p>
    <div class="tablewrap">
      <table>
        <thead><tr><th>Mesh span</th><th>Bones it may bind to</th></tr></thead>
        <tbody>__RIGROWS__</tbody>
      </table>
    </div>
  </section>

  <section class="block">
    <h2>Still to do</h2>
    <ul class="notes">
      <li><b>Import</b><span>The FBX has to be brought in through the Modding Kit's
      resource browser to become a <code>.tpac</code> the game can load. That is the one
      step that can't be scripted.</span></li>
      <li><b>Texture</b><span>The generated elephant-hide albedo is embedded in this
      review page and linked from the FBX. A dedicated normal/roughness map is the
      remaining material-quality pass.</span></li>
      <li><b>Trunk motion</b><span>Rigid to <code>horse_head</code>: it swings and bobs
      with the head but doesn't curl. Cloth simulation, as the game does for reins,
      would fix that.</span></li>
      <li><b>Verify scale</b><span>Whether a uniform per-bone scale compounds through
      the whole hierarchy is the one thing only an in-game test settles.</span></li>
    </ul>
  </section>

  <footer>
    <span>Generated by <code>tools/elephant.py</code> &middot; edit the numbers, re-run, done</span>
    <span>Rig read from <code>modding_resources/skeletons/horse_skeleton.fbx</code></span>
  </footer>
</div>

<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<script>
if(!window.THREE){
  var s=document.createElement('script');
  s.src='https://cdn.jsdelivr.net/npm/three@0.128.0/build/three.min.js';
  s.onload=function(){window.__boot&&window.__boot()};
  document.head.appendChild(s);
}
</script>
<script id="payload" type="application/json">__DATA__</script>
<script>
(function(){
"use strict";
var DATA = JSON.parse(document.getElementById('payload').textContent);
var SCALE = DATA.scale;

window.__boot = function(){
  if(!window.THREE){ document.getElementById('fallback').style.display='grid'; return; }
  delete window.__boot;
  start();
};

function start(){
  var THREE = window.THREE;
  var canvas = document.getElementById('cv');
  var renderer = new THREE.WebGLRenderer({canvas:canvas, antialias:true, alpha:true});
  renderer.setClearColor(0x000000, 0);
  renderer.setPixelRatio(Math.min(devicePixelRatio||1, 2));

  var scene = new THREE.Scene();
  var camera = new THREE.PerspectiveCamera(38, 1, 0.05, 200);

  // Model space is Z-up / +Y forward; three.js is Y-up. Rotating -90 deg about
  // X maps (x,y,z) -> (x,z,-y), which keeps the winding right-handed.
  function makeGeometry(src, colourKey){
    var g = new THREE.BufferGeometry();
    var p = src.position, n = src.normal, N = p.length;
    var pos = new Float32Array(N), nor = new Float32Array(N);
    for(var i=0;i<N;i+=3){
      pos[i]=p[i];   pos[i+1]=p[i+2];   pos[i+2]=-p[i+1];
      nor[i]=n[i];   nor[i+1]=n[i+2];   nor[i+2]=-n[i+1];
    }
    g.setAttribute('position', new THREE.BufferAttribute(pos,3));
    g.setAttribute('normal', new THREE.BufferAttribute(nor,3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(src.uv,2));
    g.setAttribute('color', new THREE.Float32BufferAttribute(src[colourKey],3));
    g.setIndex(src.index);
    return g;
  }

  var hideTexture = new THREE.TextureLoader().load(DATA.hideTexture);
  hideTexture.wrapS = hideTexture.wrapT = THREE.RepeatWrapping;
  hideTexture.repeat.set(2.5, 2.5);
  if('colorSpace' in hideTexture) hideTexture.colorSpace = THREE.SRGBColorSpace;
  else hideTexture.encoding = THREE.sRGBEncoding;
  var mat = new THREE.MeshStandardMaterial({
    map:hideTexture, color:0xffffff, vertexColors:false,
    roughness:0.93, metalness:0.0, flatShading:false
  });
  var howMat = new THREE.MeshStandardMaterial({
    color:0x6f4829, roughness:0.82, metalness:0.0, flatShading:false
  });

  var animal = new THREE.Group();
  var eleGeo = makeGeometry(DATA.elephant,'colorNatural');
  var eleGeoParts = makeGeometry(DATA.elephant,'colorParts');
  var ele = new THREE.Mesh(eleGeo, mat);
  animal.add(ele);

  var howGeo = makeGeometry(DATA.howdah,'colorNatural');
  var howGeoParts = makeGeometry(DATA.howdah,'colorParts');
  var how = new THREE.Mesh(howGeo, howMat);
  how.visible = false;
  animal.add(how);

  // Rig overlay: one line per bone, plus a marker at the rider's seat.
  var rig = new THREE.Group();
  var rigPts = [];
  DATA.bones.forEach(function(b){
    rigPts.push(b.a[0], b.a[2], -b.a[1], b.b[0], b.b[2], -b.b[1]);
  });
  var rg = new THREE.BufferGeometry();
  rg.setAttribute('position', new THREE.Float32BufferAttribute(rigPts,3));
  rig.add(new THREE.LineSegments(rg, new THREE.LineBasicMaterial({color:0xff7043})));
  var seat = new THREE.Mesh(
    new THREE.SphereGeometry(0.055, 14, 10),
    new THREE.MeshBasicMaterial({color:0xffc14a}));
  seat.position.set(DATA.seat[0], DATA.seat[2], -DATA.seat[1]);
  rig.add(seat);
  rig.visible = false;
  animal.add(rig);

  scene.add(animal);

  // A 1.75 m human, blocked in from primitives purely as a scale reference.
  var human = new THREE.Group();
  var skin = new THREE.MeshStandardMaterial({color:0x3f4d63, roughness:0.9});
  function limb(w,h,d,x,y,z){
    var m = new THREE.Mesh(new THREE.BoxGeometry(w,h,d), skin);
    m.position.set(x,y,z); human.add(m); return m;
  }
  limb(0.36,0.60,0.21, 0, 1.16, 0);          // torso
  limb(0.13,0.16,0.15, 0, 1.555, 0);         // head
  limb(0.115,0.44,0.14, 0.115, 0.62, 0);     // legs
  limb(0.115,0.44,0.14,-0.115, 0.62, 0);
  limb(0.145,0.24,0.145, 0.115, 0.24, 0);    // shins
  limb(0.145,0.24,0.145,-0.115, 0.24, 0);
  limb(0.09,0.50,0.11, 0.235, 1.14, 0);      // arms
  limb(0.09,0.50,0.11,-0.235, 1.14, 0);
  human.position.set(0.0, 0, 2.3);
  scene.add(human);

  // Ground
  var grid = new THREE.GridHelper(14, 28, 0x000000, 0x000000);
  grid.material.opacity = 0.16; grid.material.transparent = true;
  scene.add(grid);

  scene.add(new THREE.HemisphereLight(0xdfe6f0, 0x4a4238, 0.55));
  var key = new THREE.DirectionalLight(0xfff2e0, 1.15);
  key.position.set(-3.2, 5.0, 4.4); scene.add(key);
  var fill = new THREE.DirectionalLight(0x9fb6d4, 0.42);
  fill.position.set(4.6, 1.8, -3.0); scene.add(fill);

  // ---- orbit
  var az = -0.72, el = 0.20, dist = 8.2, target = new THREE.Vector3(0, 1.4, 0);
  var autoSpin = true;

  function applyCamera(){
    var ce = Math.cos(el);
    camera.position.set(
      target.x + dist * ce * Math.sin(az),
      target.y + dist * Math.sin(el),
      target.z + dist * ce * Math.cos(az));
    camera.lookAt(target);
  }

  var dragging=false, lx=0, ly=0;
  canvas.addEventListener('pointerdown', function(e){
    dragging=true; autoSpin=false; lx=e.clientX; ly=e.clientY;
    canvas.classList.add('dragging'); canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener('pointermove', function(e){
    if(!dragging) return;
    az -= (e.clientX-lx)*0.008;
    el = Math.max(-0.9, Math.min(1.35, el + (e.clientY-ly)*0.006));
    lx=e.clientX; ly=e.clientY; applyCamera();
  });
  function endDrag(e){
    dragging=false; canvas.classList.remove('dragging');
    if(e && e.pointerId!=null && canvas.hasPointerCapture(e.pointerId))
      canvas.releasePointerCapture(e.pointerId);
  }
  canvas.addEventListener('pointerup', endDrag);
  canvas.addEventListener('pointercancel', endDrag);
  canvas.addEventListener('wheel', function(e){
    e.preventDefault(); autoSpin=false;
    dist = Math.max(2.4, Math.min(20, dist * (1 + Math.sign(e.deltaY)*0.10)));
    applyCamera();
  }, {passive:false});

  // ---- controls
  var readout = document.getElementById('readout');
  function press(btn, on){ btn.setAttribute('aria-pressed', on ? 'true':'false'); }
  function isOn(btn){ return btn.getAttribute('aria-pressed')==='true'; }

  var VIEWS = {
    '34':   [-0.72, 0.20], 'side': [-Math.PI/2, 0.02],
    'front':[0, 0.05],     'top':  [-0.001, 1.32]
  };
  var viewBtns = [].slice.call(document.querySelectorAll('[data-view]'));
  viewBtns.forEach(function(b){
    b.addEventListener('click', function(){
      viewBtns.forEach(function(o){ press(o, o===b); });
      var v = VIEWS[b.dataset.view];
      az = v[0]; el = v[1]; autoSpin=false; applyCamera();
    });
  });

  var bScale=document.getElementById('bScale'), bHuman=document.getElementById('bHuman'),
      bHowdah=document.getElementById('bHowdah'), bRig=document.getElementById('bRig'),
      bParts=document.getElementById('bParts'), bWire=document.getElementById('bWire');

  function applyScale(){
    var on = isOn(bScale), s = on ? SCALE : 1.0;
    animal.scale.set(s,s,s);
    var shoulder = (1.52*s).toFixed(2);
    readout.innerHTML = 'Shoulder <b>'+shoulder+' m</b> &middot; '+
      (on ? 'in game' : 'as authored, horse size');
    dist = on ? 8.2 : 6.0;
    target.set(0, on ? 1.4 : 1.0, 0);
    applyCamera();
  }
  bScale.addEventListener('click', function(){ press(bScale, !isOn(bScale)); applyScale(); });
  bHuman.addEventListener('click', function(){
    press(bHuman, !isOn(bHuman)); human.visible = isOn(bHuman);
  });
  bHowdah.addEventListener('click', function(){
    press(bHowdah, !isOn(bHowdah)); how.visible = isOn(bHowdah);
  });
  bRig.addEventListener('click', function(){
    press(bRig, !isOn(bRig)); rig.visible = isOn(bRig);
  });
  bParts.addEventListener('click', function(){
    press(bParts, !isOn(bParts));
    var on = isOn(bParts);
    ele.geometry = on ? eleGeoParts : eleGeo;
    how.geometry = on ? howGeoParts : howGeo;
    mat.vertexColors = on;
    howMat.vertexColors = on;
    mat.needsUpdate = howMat.needsUpdate = true;
  });
  bWire.addEventListener('click', function(){
    press(bWire, !isOn(bWire)); mat.wireframe = howMat.wireframe = isOn(bWire);
  });

  function resize(){
    var r = canvas.parentElement.getBoundingClientRect();
    renderer.setSize(r.width, r.height, false);
    camera.aspect = r.width / Math.max(r.height,1);
    camera.updateProjectionMatrix();
  }
  window.addEventListener('resize', resize);

  var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  var last = performance.now();
  function frame(now){
    var dt = Math.min((now-last)/1000, 0.05); last = now;
    if(autoSpin && !reduce){ az -= dt*0.20; applyCamera(); }
    renderer.render(scene, camera);
    requestAnimationFrame(frame);
  }

  resize(); applyScale(); applyCamera();
  human.visible = true;
  requestAnimationFrame(frame);
  setTimeout(function(){ autoSpin=false; }, 14000);
}

if(window.THREE) start();
})();
</script>
"""


def main():
    payload = build_payload()
    rows = []
    for label, bl in rig_rows():
        codes = "".join(f"<code>{b}</code>" for b in bl)
        rows.append(f'<tr><td class="part">{label}</td><td>{codes}</td></tr>')

    html = (TEMPLATE
            .replace("__DATA__", json.dumps(payload, separators=(",", ":")))
            .replace("__RIGROWS__", "\n          ".join(rows))
            .replace("__TRIS__", "13,668")
            .replace("__HEIGHT__", f"{1.52 * elephant.ELEPHANT_SCALE:.2f}"))

    out = os.path.join(ART, "viewer.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"wrote {out}  ({os.path.getsize(out) / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
