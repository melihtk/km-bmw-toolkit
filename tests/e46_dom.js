const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const html=fs.readFileSync(process.argv[2],"utf8");
const src=html.slice(html.indexOf("function parseLog("),html.indexOf('$("loadLog").onclick'));
const d=JSON.parse(html.match(/<script type="application\/json" id="kmData">([^]*?)<\/script>/)[1]);
const parse=vm.runInNewContext(src+"\nparseLog",{d});
const example="Zeit [s],Uhrzeit,Drehzahl [U/min],Geschwindigkeit [km/h],Other\n0.000,09:00:00.000,950.0,,4\n0.600,09:00:00.600,920,6,4";
const r=parse(example);
assert.equal(r.ignored,1);
assert.equal(r.rows[0].values.rpm,950);
assert.equal(r.rows[0].values.speed,undefined);
assert.equal(r.rows[1].seconds,0.6);
for (const bad of [example.replace("0.600,09","0.000,09"),example.replace("950.0","NaN"),
example.replace("Other","Drehzahl [rpm]"),example.replace("09:00","25:00"),
example.replace("950.0","=1+2"),example.replace("950.0","7000"),
example.replace("km/h","mph").replace("U/min","rad/s")])assert.throws(()=>parse(bad));
console.log("PASS E46 time, channels, decimal, malformed and ambiguous inputs");
