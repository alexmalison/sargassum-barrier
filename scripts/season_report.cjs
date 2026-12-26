// Verify both sweeps and aggregate paired snapshots with their archive weights.
const fs=require("node:fs"), assert=require("node:assert/strict");
const [dir,action]=process.argv.slice(2);
const samples=require("./season_cases.cjs");
const paths=["Still","SW","NE","West","In"];
const angles=["open","main",...Array.from({length:80},(_,i)=>i-59)];
const read=(step,id)=>JSON.parse(fs.readFileSync(dir+"/"+step+"/"+id+".json","utf8"));
const cases=samples.flatMap((s,i)=>paths.map(path=>{
  const id="H"+i+"-"+path, item=read("transport",id);
  for(const [k,v] of Object.entries(s)) assert.equal(item.case[k],v);
  assert.equal(item.case.id,id);
  assert.deepEqual(item.result.map(r=>r.angle),angles);
  for(const r of item.result) {
    const sum=r.beach_m3+r.rocks_m3+r.outside_m3+r.afloat_m3+r.held_m3;
    assert(Math.abs(sum-r.front_m3)<1e-7*(1+sum));
    assert.equal(r.front_m3,item.result[0].front_m3);
  }
  return {...item,path,i};
}));
const typical=cases.filter(s=>s.case.weight);
const subset=path=>typical.filter(s=>s.path===path);
function summary(group,j) {
  const rows=group.map(s=>s.result[j]);
  const weight=group.map(s=>s.case.weight||1);
  const avg=f=>rows.reduce((n,r,i)=>n+weight[i]*f(r),0)/weight.reduce((a,b)=>a+b,0);
  const row={angle:angles[j],beach:avg(r=>r.beach_m3),held:avg(r=>r.held_m3),
    entry:avg(r=>r.entry_m3),frequent:avg(r=>Number(r.break_band===2))*100,
    occasional:avg(r=>Number(r.break_band>=1))*100};
  if(rows[0].anchor_kN!=null) {
    for(const k of ["anchor_kN","hinge_anchor_kN","hinge_eye_kN","tension_kN","net_kN","bridle_upper_kN","bridle_lower_kN","cycle_drift_m"]) {
      row[k]=Math.max(...rows.map(r=>r[k]));
      assert(Number.isFinite(row[k]));
    }
    row.grounding=rows.some(r=>r.possible_grounding);
  }
  return row;
}
const curve=g=>angles.map((_,j)=>summary(g,j));
const winner=g=>curve(g).slice(2).reduce((a,b)=>a.beach<=b.beach?a:b).angle;
const best=winner(typical);
const selected=[...new Set([-29,-25,0,best,best-1,best+1,...paths.map(p=>winner(subset(p)))])]
  .filter(a=>angles.includes(a)).sort((a,b)=>a-b);
if(action==="select") {console.log(selected.join(","));process.exit(0);}
assert.equal(action,"publish");
for(const s of cases) {
  const f=read("loads",s.case.id);
  assert.deepEqual(f.case,s.case);
  assert.deepEqual(f.result.map(r=>r.angle),["open","main",...selected]);
  for(const r of f.result) {
    const row=s.result[angles.indexOf(r.angle)];
    for(const k of Object.keys(row)) assert.equal(r[k],row[k]);
    Object.assign(row,r);
  }
}
const out="reports/angle-study/";
fs.mkdirSync(out,{recursive:true});
const lines=cases.flatMap(s=>s.result.map(r=>({...s.case,...r})));
const keys=[...new Set(lines.flatMap(Object.keys))];
const format=v=>typeof v==="number"?Number(v.toFixed(7)):v;
fs.writeFileSync(out+"weather-cases.csv",[keys.join(","),...lines.map(row=>
  keys.map(k=>format(row[k])).join(","))].join("\n")+"\n");
const omissions=samples.flatMap((s,i)=>s.weight?[winner(typical.filter(t=>t.i!==i))]:[]);
const results={selected,omissions,groups:[typical,...paths.map(subset),...samples.flatMap((s,i)=>
  s.weight?[]:[cases.filter(c=>c.i===i)])].map(curve),events:samples.filter(s=>!s.weight)};
const template=fs.readFileSync("scripts/season_report.html","utf8");
fs.writeFileSync(out+"weather.html",template.replace("__RESULTS__",()=>JSON.stringify(results,(_,v)=>format(v))));
console.log("Best angle",best,"checked",selected,"main, mapped, best",results.groups[0].filter(r=>["main",-25,best].includes(r.angle)));
