// Cluster real UTC hours within height bands. Preserve covariation by selecting
// the nearest complete archived hour, including its direction and mean period.
const assert = require("node:assert/strict");
const w = require("../data/metocean/2024-25-era5.json").hourly;
const s = require("../data/metocean/2024-25-mfwam.json").hourly;
assert.deepEqual(w.time,s.time);
const hours = w.time.map((time,i) => ({
  source:time+"Z",wind_mps:w.wind_speed_10m[i],wind_from:w.wind_direction_10m[i],
  height:s.wave_height[i],period:s.wave_period[i],from:s.wave_direction[i]
})).filter(x => x.from>=87 && x.from<=167);
const sq = x => x*x;
function dist(a,b) {
  return sq((a.height-b.height)/0.25)+sq((a.period-b.period)/1.25)+sq((a.from-b.from)/20)
    +sq((a.u-b.u)/3)+sq((a.v-b.v)/3);
}
function cluster(items,count) {
  for(const a of items) {
    a.u=a.wind_mps*Math.sin(a.wind_from*Math.PI/180);
    a.v=a.wind_mps*Math.cos(a.wind_from*Math.PI/180);
  }
  const seeds=[items[0]];
  while(seeds.length<count) {
    const distances=items.map(x=>Math.min(...seeds.map(y=>dist(x,y))));
    seeds.push(items[distances.indexOf(Math.max(...distances))]);
  }
  const groups=seeds.map(()=>[]);
  for(let step=0;step<60;step++) {
    for(const g of groups) g.length=0;
    for(const a of items) {
      const d=seeds.map(b=>dist(a,b));
      groups[d.indexOf(Math.min(...d))].push(a);
    }
    let stable=true;
    groups.forEach((g,i)=>{
      assert(g.length);
      const mean={};
      for(const key of ["height","period","from","u","v"])
        mean[key]=g.reduce((sum,x)=>sum+x[key],0)/g.length;
      const rep=g.reduce((a,b)=>dist(a,mean)<=dist(b,mean)?a:b);
      if(seeds[i]!==rep) stable=false;
      seeds[i]=rep;
    });
    if(stable) break;
  }
  return seeds.map(({u,v,...a},i)=>({...a,weight:groups[i].length}));
}
const samples=[[0,0.6,5],[0.6,1,10],[1,1.5,9],[1.5,2,5],[2,4,3]].flatMap(
  ([lo,hi,n])=>cluster(hours.filter(c=>c.height>=lo && c.height<hi),n));
assert.equal(samples.reduce((n,c)=>n+c.weight,0),16712);
const peak=(start,end)=>hours.filter(x=>x.source>=start && x.source<end)
  .reduce((a,b)=>a.height>=b.height?a:b);
const june=peak("2024-06-17","2024-06-20");
const i=hours.indexOf(june);
const events=[hours[i-24],june,hours[i+24],peak("2024","2026")];
assert.equal(Date.parse(events[2].source)-Date.parse(events[0].source),48*3600000);
module.exports=[...samples,...events.map(({u,v,...a})=>({...a,weight:0}))];
