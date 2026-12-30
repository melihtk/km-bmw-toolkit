/* Offline contract tests for the shipped HTML. No browser, port or external package required. */
"use strict";
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync(process.argv[2]||"KM-Diagnose.html","utf8");
const source=html.split("<script>")[1].split("</script>")[0];
class Element {
 constructor(tag){this.tagName=tag;this.children=[];this.value="";this.dataset={};this.style={};this.hidden=false;this.checked=false;this.textContent=""}
 append(...els){this.children.push(...els)}
 replaceChildren(...els){this.children=[...els]}
 setAttribute(k,v){this[k]=v}
 click(){if(!this.disabled&&this.onclick)return this.onclick()}
 getContext(){return new Proxy({},{get:()=>()=>{}})}
}
const ids={};
for(const m of html.matchAll(/<(\w+)[^>]*\sid="([^"]+)"/g)){
 assert(!ids[m[2]],"duplicate "+m[2]);ids[m[2]]=new Element(m[1]);
}
const buttons=Array.from(html.matchAll(/data-tab="(\w+)"/g),m=>Object.assign(new Element("button"),{dataset:{tab:m[1]}}));
const document={getElementById:id=>ids[id],createElement:t=>new Element(t),querySelectorAll:()=>buttons};
const context={location:{hash:"#km-4425"},window:{addEventListener(){}},navigator:{},document,TextEncoder,TextDecoder,AbortController,
  isSecureContext:true,setTimeout,clearTimeout,console};
vm.runInNewContext(source+"\nglobalThis.exported={parseReport,cleanExport,curves,allowed,sample,usePort,headUnit,identity,vehicles,dtc,payload,advice};",context);
const km=context.exported;
const {parseReport:parse,sample}=km;
const cases=[];
function test(name,fn){cases.push([name,fn])}
function mockPort(responses){
 let closed=0,queue="",pending,commands=[],released=0;
 const reader={async read(){return new Promise(resolve=>{
   if(queue==="stall"){pending=resolve;return}
   resolve({value:new TextEncoder().encode(queue),done:false});
  })},async cancel(){if(pending)pending({done:true})},releaseLock(){released++}};
 const writer={async write(b){const q=new TextDecoder().decode(b);assert(q.endsWith("\r"));
    commands.push(q.trim());assert(km.allowed(q.trim()));queue=responses[q.trim()]||"NO DATA>";},
   async abort(){},releaseLock(){released++}};
 const port={async open(o){assert.equal(o.baudRate,38400)},async close(){closed++},
    readable:{getReader:()=>reader},writable:{getWriter:()=>writer}};
 return {port,commands,verify(){assert.equal(closed,1);assert.equal(released,2)}};
}
const fixed={ATI:"ELM327 v1.5",ATDPN:"A6","0100":"410080000000","0101":"410182000000","03":"430204012463"};
test("Only a public model number is used to preselect a vehicle",()=>{
 assert.equal(ids.make.value,"Volkswagen");assert.equal(ids.model.value,"Scirocco");
});
test("Catalog covers required makes",()=>{
 const a=km.vehicles;
 assert.equal(Object.keys(a).length,142); assert.equal(Object.values(a).flat().length,4642);
 for(const make of ["BMW","Volkswagen","Audi","Mercedes-Benz","Peugeot","Opel"])assert(a[make].length>0);
 assert.equal(a.Volkswagen.filter(x=>x[0]==="Scirocco").length,3);
});
test("Disallowed commands",()=>{
 for(const bad of ["04","07","0902","03\r04","ATZ","ATSH","22","0100 ","0100\r","0101A","14","2E","31","2F","10","27"])assert(!km.allowed(bad));
});
test("Sensor coverage and unit conversions",()=>{
 const r=parse("41 00 18 3B 80 01\n4104FF\n410550\n410B64\n410C0FA1\n410D00\n410F00\n411004D2\n411133\n412000182001\n412CFF\n412D80\n413364\n414044000010\n414236B0\n414650\n415C78");
 assert.equal(r.capabilities.length,14);
 assert.equal(r.values[12],1000.25);assert.equal(r.values[13],0);assert.equal(r.values[16],12.34);
 assert.equal(r.values[44],100);assert.equal(r.values[45],0);assert.equal(r.values[51],100);
 assert.equal(r.values[66],14);assert.equal(r.values[70],40);assert.equal(r.values[92],80);
});
test("Masks, duplicate and truncated records",()=>{
 for(const s of ["410000000000\n410C0000","410000100000\n410C00","410000100000\n410C0000\n410C0000",
    "410000000000\n412000000000","410000000000\n414236B0","410000000000\n7E8 03 41 0C","410000000000\n410C0020\r410C0040"])
  assert.throws(()=>parse(s));
});
test("VCDS addresses stay separate",()=>{
 const r=parse("Address 01: Engine\n P0401 - 000\nAdresse 02: Test\n P0401 - 001\n12345 - 000");
 assert.equal(r.codes.length,2);assert.equal(r.codes[1].unit,"VAG 02");assert.equal(r.modules.length,2);
});
test("OP-COM status, suffix and count",()=>{
 const raw="OP-COM\nTotal number of fault codes: 2\nP0401 - Test\n(02) - Not Present\nP0401 - Test (03) - Present";
 const r=parse(raw);assert.equal(r.codes.length,2);assert.equal(r.codes[0].status,"Not Present");assert.equal(r.codes[1].detail,"03");
 assert.throws(()=>parse(raw.replace(": 2",": 3")));
});
test("No raw labels or vehicle IDs in JSON",()=>{
 const r=parse("Address 01: private\nP2463 - private\nP20EE:11 - private");
 assert.equal(r.codes.length,2);assert(!JSON.stringify(km.cleanExport(r)).includes("private"));
 r.ids["ECU-Name"]=["private"];assert(!JSON.stringify(km.cleanExport(r)).includes("private"));
 assert.throws(()=>parse("P9999"));assert.throws(()=>parse("P0000"));assert.throws(()=>parse("A".repeat(262145)));
});
test("Existing KM snapshots and DTC exports",()=>{
 const base={source:"OBD-II Mode 01",schema:"km.obd.snapshot/1",measured_utc:"2026-01-01T00:00:00Z",
 vehicle_identified:false,support_0100:"00100000",sensors:[{pid:"010C",value:0,supported:true,unit:"U/min"}]};
 assert.equal(parse(JSON.stringify(base)).values[12],0);
 for(const patch of [{support_0100:"00000000"},{vehicle_identified:true},{sensors:[{...base.sensors[0],value:-1}]},{sensors:base.sensors.concat(base.sensors)}])
  assert.throws(()=>parse(JSON.stringify({...base,...patch})));
 const dtcs={...base,schema:"km.obd.read/1",source:"OBD-II CAN",request:"03",values:["P0401"]};
 assert.equal(parse(JSON.stringify(dtcs)).codes[0].code,"P0401");
 assert.throws(()=>parse(JSON.stringify({...dtcs,request:"0902"})));
});
test("HU reports and validated DPF / AGR fields",()=>{
 const d={schema:"km.diagnostics/1",measured_at:"2026-03-01T04:05:06Z",source:"private",
 readings:{dpf_pressure:{unit:"mbar",value:0},egr_faults:{unit:"codes",value:["P0401"]},regeneration:{unit:"status",value:"private"}}};
 const r=parse(JSON.stringify(d));
 assert.equal(r.signals[0].value,0);assert.equal(r.codes[0].unit,"AGR");
 assert(!JSON.stringify(km.cleanExport(r)).includes("private"));
 assert.throws(()=>parse(JSON.stringify(d).replace("mbar","Pa")));
 assert.throws(()=>parse(JSON.stringify(d).replace("03-01","02-31")));
 assert.throws(()=>parse(JSON.stringify(d).replace('"value":0','"value":1,"value":0')));
 d.schema="km.hu.signals/1";
 d.readings={rail_actual:{unit:"bar",value:121},correction4:{unit:"mg/Hub",value:-0.2}};
 assert.equal(parse(JSON.stringify(d)).signals[1].value,-0.2);
});
test("Inventory does not infer a vehicle or accept duplicate addresses",()=>{
 const a={series:"T",address:"01",ecu:"ECU-A",hardware:"H",software:"S",source:"private"};
 const doc={schema:"km.inventory/1",series:"T",units:[a,{...a,address:"02",ecu:"ECU-B"}]};
 const r=parse(JSON.stringify(doc));assert.equal(r.controllers[1][1],"ECU-B");
 for(const bad of [{address:"0x1"},{series:"Y"},{software:""}])
  assert.throws(()=>parse(JSON.stringify({...doc,units:[a,{...doc.units[1],...bad}]})));
});
test("Save and reopen measured values, codes and dyno curves",()=>{
 for(const data of ["P0401\nP2463","410000100000\n410C0FA1","Address 01: Test\nP0100 - X"]){
  const before=km.cleanExport(parse(data)),after=km.cleanExport(parse(JSON.stringify(before)));
  for(const key of ["values","modules"])assert.equal(JSON.stringify(before[key]),JSON.stringify(after[key]));
  assert.equal(after.codes[0]?.code,before.codes[0]?.code);
 }
 const d=km.cleanExport(parse("P2463"));
 d.codes[0].status="private";assert.throws(()=>parse(JSON.stringify(d)));
 d.codes=[];d.curves=km.curves("rpm;vorher_nm;nachher_nm\n1000;20;22\n3000;200;220");
 d.curves[1].vorher_kw=10;
 assert.equal(parse(JSON.stringify(d)).curves[1].vorher_kw,62.83);
});
test("Service 03 guarded and decoded",async()=>{
 const r=await sample(async q=>fixed[q],"codes");assert.equal(r.codes[0].code,"P0401");assert.equal(r.codes[1].code,"P2463");
 for(const bad of [{"03":"4301FF10"},{"03":"430204010401"},{ATDPN:"A3"},{"0101":"4101FF000000"},{"0100":"410000000000"},{ATI:"unknown"}])
  await assert.rejects(sample(async q=>({...fixed,...bad})[q],"codes"));
});
test("Only advertised PIDs",async()=>{
 const sent=[];
 const r=await sample(async q=>{sent.push(q);return {...fixed,"0100":"410000080000","010D":"410D28"}[q]},"sensors");
 assert.deepEqual(sent,["ATI","0100","010D"]);assert.equal(r.values[13],40);
});
test("Service 09 CVN and segmented name",async()=>{
 const got=await sample(async q=>({...fixed,"0900":"490004000000","0906":"49060112345678"})[q],"ids");
 assert.equal(got.ids.CVN[0],"12345678");
 const original="017\r0: 49 0A 01 54 45 53\r1: 54 20 20 20 20 20 20\r2: 20 20 20 20 20 20 20\r3: 20 20 20";
 assert.equal(km.identity(10,km.payload("090A",original))[0],"TEST");
 assert.throws(()=>km.payload("090A",original.replace("1:","4:")));
 assert.throws(()=>km.payload("0100","410000100000\r410000100000"));
});
test("Port lifecycle and prompt handling",async()=>{
 const m=mockPort({ATI:"ATI\rELM327 v1.5\r>", "0100":"0100\rSEARCHING...\r41 00 00 10 00 00\r>", "010C":"410C0FA0>"});
 const r=await km.usePort(new AbortController(),38400,"sensors",async()=>m.port);
 assert.equal(r.values[12],1000);m.verify();
});
test("Disconnect, cancellation and timeout",async()=>{
 for(const fail of ["NO DATA>","stall","4100>"]){
  const m=mockPort({ATI:"ELM327 v1.5>","0100":fail});
  const ctl=new AbortController();
  if(fail==="stall")setTimeout(()=>ctl.abort(),20);
  await assert.rejects(km.usePort(ctl,38400,"sensors",async()=>m.port));m.verify();
 }
 const m=mockPort({ATI:"stall"});context.setTimeout=(fn)=>setTimeout(fn,10);
 await assert.rejects(km.usePort(new AbortController(),38400,"sensors",async()=>m.port),/Zeit/);
 m.verify();context.setTimeout=setTimeout;
});
test("Headunit boundaries",()=>{
 assert(km.headUnit("e4","NBTevo_E16382A").includes("F22"));
 assert(km.headUnit("nbt","NBTevo_E16382A").includes("Widerspruch"));
 assert(km.headUnit("e56","NBTevo_E15501A").includes("Widerspruch"));
 assert(!km.headUnit("e4","NBTevo_XXX").includes("führt"));
});
test("Dynamometer calculations and invalid inputs",()=>{
 const head="rpm;vorher_nm;nachher_nm\n";
 const rows=km.curves(head+"1000;120;150\n3000;200;220");
 assert.equal(rows[1].vorher_kw,62.83);
 for(const v of ["3000;1;2\n2000;3;4","1;2;3\n1;3;4","1;2;3\n2;=12;4"])assert.throws(()=>km.curves(head+v));
});
test("DOM clears previous data and selections",()=>{
 assert(ids.connect.disabled);ids.format.value="auto";ids.input.value="P0401";ids.parse.click();
 assert(!ids.save.disabled);assert(ids.title.textContent.includes("Fehler"));
 ids.input.oninput();assert(ids.save.disabled);assert.equal(ids.details.children.length,0);
 ids.make.value="Volkswagen";ids.make.onchange();ids.model.value="Scirocco";ids.model.oninput();
 buttons[2].click();assert(ids.hint.textContent.includes("2016"));ids.family.value="e4";ids.fw.value="NBTevo_E16382A";ids.fw.oninput();
 assert(ids.message.textContent.includes("F23"));ids.reset.click();assert.equal(ids.input.value,"");
});
test("Only serial adapters can start a request",async()=>{
 let selections=0;context.navigator.serial={requestPort:()=>{selections++}};
 for(const kind of ["ble","carly","enet","kcan","op","vag",""]){
  buttons[1].click();ids.adapter.value=kind;ids.adapter.onchange();
  ids.rate.value="38400";ids.confirm.checked=true;ids.confirm.onchange();
  assert(ids.connect.disabled);await ids.connect.click();assert.equal(selections,0);
 }
 ids.adapter.value="op";ids.adapter.onchange();ids.toReport.click();assert.equal(ids.format.value,"op");
 for(const [brand,name,year] of [["Audi","A3","2017"],["BMW","Series 2","2017"],["Peugeot","308","2016"],["Mercedes-Benz","C-Class","2019"],["Opel","Astra","2016"]]){
  ids.make.value=brand;ids.make.onchange();ids.model.value=name;buttons[2].click();assert(ids.hint.textContent.includes(year));
 }
});
test("UI read then malformed adapter",async()=>{
 buttons[1].click();ids.adapter.value="vlink";ids.mode.value="codes";ids.rate.value="38400";
 const good=mockPort(Object.fromEntries(Object.entries(fixed).map(([k,v])=>[k,v+">"])));
 context.navigator.serial={requestPort:async()=>good.port};
 ids.confirm.checked=true;ids.confirm.onchange();await ids.connect.click();
 assert(!ids.save.disabled);assert.equal(ids.link.textContent,"Nicht verbunden");good.verify();
 const bad=mockPort({ATI:"BAD>"});context.navigator.serial.requestPort=async()=>bad.port;
 ids.confirm.checked=true;ids.confirm.onchange();await ids.connect.click();
 assert(ids.save.disabled);assert.equal(ids.details.children.length,0);bad.verify();
});
(async()=>{for(const [name,fn] of cases){
 try{await fn()}catch(e){console.error(name);throw e}
}console.log(cases.length+" RC14 checks passed")})().catch(err=>{console.error(err.message,err.stack.split("\n")[1]);process.exitCode=1});
