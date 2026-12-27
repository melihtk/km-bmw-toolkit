/* Lightweight offline DOM contract test, not a visual browser test. */
const assert=require("node:assert/strict"), fs=require("node:fs"), vm=require("node:vm");
const html=fs.readFileSync(process.argv[2],"utf8");
const data=html.match(/<script type="application\/json" id="kmData">([^]*?)<\/script>/)[1];
const script=html.match(/<script>\s*([^]*?)<\/script>/)[1];
class Element {
  constructor(tag){this.tagName=tag;this.children=[];this.dataset={};this.style={};this.attrs={};this.value="";this.textContent="";this.events={};}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(...nodes){this.children=nodes;}
  get rows(){return this.children;}
  setAttribute(k,v){this.attrs[k]=v;}
  getAttribute(k){return this.attrs[k];}
  addEventListener(k,v){this.events[k]=v;}
  focus(){}
  click(){this.clicked=true;}
}
const ids={};for(const m of html.matchAll(/\bid="([^"]+)"/g))ids[m[1]]=new Element("id");
ids.kmData.textContent=data;
let tick=null;
const document={getElementById:id=>ids[id],createElement:t=>new Element(t),createElementNS:(_,t)=>new Element(t),addEventListener:()=>{}};
let exported;
vm.runInNewContext(script,{document,Blob,URL:{createObjectURL:b=>{exported=b;return 'blob:local';}},setTimeout:()=>{},setInterval:f=>(tick=f,1),clearInterval:()=>{tick=null;}});
const values=()=>ids.meters.children.map(box=>box.children[1].children[0].textContent);
assert.equal(ids.profile.children.length,17);
assert.equal(ids.tabs.children.length,4);
assert.equal(ids.matrix.children.length,17);
assert.equal(values().length,6);
assert(values().every(v=>v!=="—"));
ids.profile.value="evo6";ids.profile.onchange();assert(ids.profileTitle.textContent.includes("ID6"));
assert(ids.matrix.children.find(row=>row.dataset.profile==="evo6").dataset.current==="true");
ids.actual.onclick();assert(values().every(v=>v==="—"));assert(ids.play.disabled);assert(ids.frame.disabled);
assert(ids.status.textContent.includes("KEINE LIVE-DATEN"));
ids.demo.onclick();assert(values().every(v=>v!=="—"));assert(!ids.play.disabled);
ids.tabs.children[2].events.click();assert.equal(ids.meters.children[0].children[0].children[0].textContent,"Kühlmittel");
ids.frame.value="30";ids.frame.oninput();assert.equal(ids.time.textContent,"15,0 s");
ids.play.onclick();assert(tick);tick();assert.equal(ids.frame.value,31);ids.play.onclick();assert.equal(tick,null);
assert.equal(ids.play.getAttribute("aria-pressed"),"false");
console.log("PASS dashboard DOM contract: profile switch, 17 matrix rows, 4 tabs, actual unavailable, six tiles, slider, play/pause.");
ids.layout.value="e92";ids.layout.onchange();
assert.equal(ids.tabs.children.length,3);
assert(values().every(v=>v==="—"));
const sel=ids.slots.children[0].children[0];
sel.value="oil";sel.onchange();
assert.equal(ids.meters.children[0].children[0].children[0].textContent,"Motoröl");
ids.undo.onclick();
assert.equal(ids.meters.children[0].children[0].children[0].textContent,"Drehzahl");
ids.layout.value="standard";ids.layout.onchange();assert.equal(ids.tabs.children.length,4);
(async()=>{
 ids.layout.value="e92";ids.layout.onchange();
 assert.equal(ids.signals.children.length,20);
 assert.equal(ids.compact.children.length,4);
 const change=k=>{const s=ids.slots.children[0].children[0];s.value=k;s.onchange();};
 change("voltage");ids.tabs.children[1].events.click();change("rpm");ids.saveLayout.onclick();
 const raw=await exported.text(),cfg=JSON.parse(raw);
 assert.deepEqual(Object.keys(cfg),["schema","pages"]);
 assert.equal(cfg.pages.Übersicht[0],"voltage");assert.equal(cfg.pages.Aufladung[0],"rpm");
 const loadFile=async text=>ids.openLayout.onchange({target:{files:[new Blob([text])]}});
 change("oil");await loadFile(raw);assert.equal(ids.slots.children[0].children[0].value,"rpm");
 cfg.pages.Diesel[0]="bad";await loadFile(JSON.stringify(cfg));
 assert(ids.layoutMsg.textContent.includes("Ungültig"));assert.equal(ids.slots.children[0].children[0].value,"rpm");
 ids.undo.onclick();assert.equal(ids.slots.children[0].children[0].value,"oil");
 assert(values().every(v=>v==="—"));
 const replay=async text=>ids.csvInput.onchange({target:{files:[new Blob([text])]}});
 const csv="s;rpm_Umin;speed_kmh;coolant_C;oil_C\n0;800;0;25;\n0.5;900;4;26;20";
 ids.tabs.children[0].events.click();await replay(csv);assert(ids.status.textContent.includes("SIMULATION"));assert.equal(ids.frame.max,1);
 ids.play.onclick();tick();assert.equal(ids.frame.value,1);tick();assert.equal(tick,null);
 for(const bad of ["speed_mph","coolant_F","oil_K","rpm_hz","NaN","1.5","99999"]){await replay(csv.replace(bad.includes("_")?bad.split("_")[0]+({speed:"_kmh",coolant:"_C",oil:"_C",rpm:"_Umin"})[bad.split("_")[0]]:bad==="1.5"?"0.5":"900",bad));assert(ids.csvMsg.textContent.includes("abgelehnt"));assert(values().every(v=>v==="—"));}
 console.log("PASS local E92 blob roundtrip, rejection and undo");
})().catch(e=>{console.error(e);process.exitCode=1;});
