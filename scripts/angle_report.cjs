// Join the independent force and transport runs, checking their shared inputs and outcomes.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const [input, out] = process.argv.slice(2);
const read = path => JSON.parse(fs.readFileSync(path, "utf8"));
const cases = fs.readdirSync(input + "/full").filter(n => n.endsWith(".json")).sort()
  .map(n => read(input + "/full/" + n));
const core = cases.filter(s => s.case.group === "core");
const checks = cases.filter(s => s.case.group === "direction");
const ids = new Set(cases.map(s => s.case.id));
assert.deepEqual([ids.size, cases.length, core.length, checks.length], [156,156,60,24]);
const ns = Array.from({length:80}, (_,i) => i-59);
const angles = ["open","main",...ns];
const forces = ["tension_kN","anchor_kN","bridle_upper_kN","bridle_lower_kN","net_kN"];
let forceAngles;
for (const s of cases) {
  assert.deepEqual(s.result.map(r => r.angle),angles);
  for (const r of s.result) {
    assert(Object.values(r).every(v => typeof v !== "number" || Number.isFinite(v)));
    const sum = r.beach_m3+r.rocks_m3+r.held_m3+r.afloat_m3+r.outside_m3;
    assert(Math.abs(sum-r.front_m3)<1e-7*(1+sum));
    assert.equal(r.front_m3,s.result[0].front_m3);
  }
  if (s.case.group !== "core") continue;
  const file = read(input + "/loads/" + s.case.id + ".json");
  assert.deepEqual(file.case,s.case);
  const selected = file.result.slice(1).map(r=>r.angle);
  assert.equal(new Set(selected).size,23);
  forceAngles ??= selected;
  assert.deepEqual(selected,forceAngles);
  for (const row of file.result) {
    const ref = s.result[angles.indexOf(row.angle)];
    for (const k of Object.keys(ref)) assert.equal(row[k],ref[k],s.case.id+" "+k);
    if (row.angle !== "open") {
      assert(forces.every(k=>row[k]>0 && Number.isFinite(row[k])));
      assert.equal(typeof row.possible_grounding,"boolean");
    }
    Object.assign(ref,row);
  }
}
const mean = a => a.reduce((u,v)=>u+v,0)/a.length;
const summary = (group,angle) => {
  const rows = group.map(s=>s.result[angles.indexOf(angle)]);
  const avg = key => mean(rows.map(r=>r[key]));
  const item = {angle};
  for (const k of Object.keys(rows[0]).filter(k=>k.endsWith("_m3"))) item["mean_"+k]=avg(k);
  item.worst_excess_m3 = Math.max(...group.map((s,i)=>rows[i].beach_m3 -
    Math.min(...s.result.slice(2).map(r=>r.beach_m3))));
  if (rows[0].tension_kN != null) {
    for (const k of forces) {
      const peak = Math.max(...rows.map(r=>r[k]));
      const i = rows.findIndex(r=>r[k]===peak);
      item["max_"+k]=peak;
      item[k+"_case"]=group[i].case.id;
      if(k!=="net_kN") item[k+"_leg"]=rows[i][k.replace("_kN","_leg")];
    }
    item.grounding_flags=rows.filter(r=>r.possible_grounding).length;
    item.max_cycle_drift_m=Math.max(...rows.map(r=>r.cycle_drift_m));
  }
  return item;
};
const summaryRows=angles.map(a=>summary(core,a));
const metrics=["beach_m3","entry_m3","held_m3"];
const pack = group => angles.map(a=>{
  const rows=group.map(s=>s.result[angles.indexOf(a)]);
  return metrics.map(k=>mean(rows.map(r=>r[k])));
});
const names=["Still","SW","NE","West","In"];
const curves=[core,...names.map(n=>core.filter(s=>s.case.id.endsWith("-"+n)))].map(pack);
const beach=s=>s.result.slice(2).map(r=>r.beach_m3);
const average=group=>ns.map((a,j)=>mean(group.map(s=>s.result[j+2].beach_m3)));
const winner=arr=>ns[arr.indexOf(Math.min(...arr))];
const one=key=>cases.find(s=>s.case.id===key);
const influence=one("Reef-NE");
const rest=core.filter(s=>s!==influence);
const repl=[influence,...checks].map(s=>average([...rest,s]));
const replacement=ns.map((_,i)=>mean(repl.map(v=>v[i])));
const changed=cases.filter(s=>!["core","direction"].includes(s.case.group));
const bases=[...new Set(changed.map(s=>s.case.id.split("-").slice(0,2).join("-")))].map(one);
const sensitivity=["core",...new Set(changed.map(s=>s.case.group))].map(tag=>{
  const group=tag==="core"?bases:changed.filter(s=>s.case.group===tag);
  assert.equal(group.length,6);
  const y=average(group);
  return [tag,winner(y),Math.min(...y),y[34],y[37]];
});
const results={curves,summaryRows,sensitivity,omitted:winner(average(rest)),
  probe:winner(replacement),votes:repl.map(winner),probe25:replacement[34],probe22:replacement[37],
  reef:beach(influence),profiles:core.filter(s=>s.case.id.endsWith("-Still")).map(s=>s.case),
  example:core.find(s=>s.case.id==="Reef-In").case.current_to};
const csv=(path,rows)=>{
  const keys=[...new Set(rows.flatMap(Object.keys))];
  const cell=x=>typeof x==="number"?Number(x.toFixed(8)):
    x==null?"":'"'+String(x).replaceAll('"','""')+'"';
  fs.writeFileSync(out+"/"+path,[keys.join(","),...rows.map(r=>keys.map(k=>cell(r[k])).join(","))].join("\n")+"\n");
};
fs.mkdirSync(out,{recursive:true});
csv("angles.csv",summaryRows);
csv("scenarios.csv",cases.flatMap(s=>s.result.map(r=>({...s.case,...r}))));
const html=fs.readFileSync("scripts/angle_report.html","utf8");
const data=JSON.stringify(results,(_,v)=>typeof v==="number"?+v.toFixed(7):v).replaceAll("<","\\u003c");
fs.writeFileSync(out+"/extension.html",html.replace("__DATA__",()=>data));
console.log("Mean beach minimum",winner(average(core)),"NE grid",results.probe,results.votes);
