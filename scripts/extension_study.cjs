// Whole-bay screening with the same input grid, transport and component solvers as the viewer.
// Run from the checkout root. Each process works on one forcing at a time.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const { site, saved, archive, run, north, driftWeather, seaState, layout, arm, drift, water,
  check, localFlow, scenarioPeaks, reachAxes, bearing, surveyed } = require("./bay_model.cjs");
const shore = (site.frame.grid_bearing_deg + 270) % 360;
const rows = file => {
  const [head, ...lines] = fs.readFileSync("data/metocean/" + file + ".csv","utf8").trim().split(/\r?\n/);
  const names = head.split(",");
  return new Map(lines.map(line => {
    const values = line.split(",");
    return [values[0], Object.fromEntries(names.map((key,i) => [key,values[i]]))];
  }));
};
const wind = rows("june2024_offshore_wind_era5"), waves = rows("june2024_offshore_waves_openmeteo");
const dec = rows("dec2026_cotimed_metocean_bundle");
const climates = [
  ["SE", "Viewer opening", 8,135,1,6.5,0],
  ["Reef", "15 Apr 2026 photo fit", 4,90,1.2,6.4,107],
  ...archive.archive.hours.map((w,i) => {
    const s = archive.marine.hours[i];
    return ["Apr"+w.time.slice(8,10), w.time+"-05:00", w.wind_speed_10m, w.wind_direction_10m,
      s.wave_height, s.wave_period, s.wave_direction];
  }),
  ...["2024-06-04T00:00:00Z","2024-06-09T05:00:00Z","2024-06-21T14:00:00Z",
    "2024-06-18T03:00:00Z","2026-12-12T14:00:00Z","2026-12-11T02:00:00Z"].map(time => {
      const june = time.startsWith("2024"), w = (june ? wind : dec).get(time);
      const s = (june ? waves : dec).get(time), k = june ? "mfwam_" : "model_mfwam_";
      const fields = [w.era5_ocean_wspd10_m_s, w.era5_ocean_wdir_from_degT,
        s[k+"hs_m"],s[k+"tm_s"],s[k+"dir_from_degT"]];
      assert(fields.every(v => v && isFinite(v)));
      return [(june ? "Jun" : "Dec")+time.slice(8,10),time,...fields.map(Number)];
    })
];
const currents = [["Still",0,180],["SW",0.2,215],["NE",0.2,35],["West",0.2,270],["In",0.35,shore]];
const cases = [];
for (const [name,source,wind_mps,wind_from,height,period,from] of climates)
  for(const [direction,current_mps,current_to] of currents)
    cases.push({id:name+"-"+direction,group:"core",source,wind_mps,wind_from,height,period,from,
      current_mps,current_to,level:0,inferredCrest:true,windage:3,grip:0.5,escape:0.35,
      influx:100,pattern:false,hours:24});
const base = id => cases.find(c => c.id === id);
for (const id of ["Reef-SW","SE-Still","Apr20-SW","Jun21-West","Jun18-In","Dec12-NE"]) {
  for(const [tag,settings] of Object.entries({
    low:{level:-0.30}, high:{level:0.30}, survey:{inferredCrest:false},
    streaks:{pattern:true}, light:{windage:2}, heavy:{windage:4},
    loose:{grip:0.25}, tight:{grip:0.75}, leaky:{escape:0.25}, firm:{escape:0.45},
    surge:{influx:1000}, short:{hours:6}
  })) cases.push({...base(id),id:id+"-"+tag,group:tag,...settings});
}
// Probe the influence of the single NE case with the April photo's weather.
// Its current is hypothetical. The photo itself was fitted with SW flow.
for (const current_to of [15,25,35,45,55]) {
  for (const current_mps of [0.1,0.15,0.2,0.25,0.3]) {
    if (current_to===35 && current_mps===0.2) continue;
    cases.push({...base("Reef-NE"), id:`Reef-NE-${current_to}-${current_mps}`,
      group:"direction",current_to,current_mps});
  }
}
const all = Array.from({length:saved.arm_depth.length},(_,i)=>saved.least_deg+i);
const [out,mode="transport",index="0",workers="1",selection="all",group="all"] = process.argv.slice(2);
assert(out && ["loads","transport"].includes(mode));
const angles = selection==="all" ? all : selection.split(",").map(Number);
assert(angles.every(a=>all.includes(a)));
fs.mkdirSync(out,{recursive:true});
const seasonal = group==="season";
const zones = seasonal && new Function(fs.readFileSync("src/barrier/three/breakers.js","utf8")
  .split("function comparisonAlerts")[0]+";return breakingZones")();
if(seasonal) {
  cases.length=0;
  require("./season_cases.cjs").forEach((weather,i)=>{
    for(const [direction,current_mps,current_to] of currents)
      cases.push({...weather,id:"H"+i+"-"+direction,group,current_mps,current_to,
        level:0,inferredCrest:true,windage:3,grip:0.5,escape:0.35,influx:100,pattern:false,hours:24});
  });
}
const started = Date.now();
for (const [i,c] of cases.entries()) {
  if (i % Number(workers) !== Number(index)) continue;
  if (group!=="all" && c.group!==group) continue;
  const path = out+"/"+c.id+".json";
  if (fs.existsSync(path)) continue;
  const {wind_mps,wind_from,current_mps,current_to,from,height,...rest} = c;
  Object.assign(driftWeather,{wind_mps,wind_from,current_mps,current_to});
  Object.assign(seaState,rest,{from});
  const flow = water(height,from ? reachAxes(bearing(from+180),north) : [0,1]);
  const bare = check(null,true);
  const measure = (angle,r) => {
    const b=r.balance, a=r.build;
    assert.equal(b.supplied,bare.balance.supplied);
    const row={angle,front_m3:b.supplied/300,entry_m3:b.entered/300,beach_m3:b.beach/300,
      rocks_m3:b.rocks/300,held_m3:b.held/300,afloat_m3:b.afloat/300,outside_m3:b.outside/300,
      under_m3:a?a.under_t/0.3:0,overflow_m3:a?a.past_t/0.3:0,ends_m3:a?a.off_t/0.3:0,
      south_m3:b.parts[0]/300,middle_m3:b.parts[1]/300,north_m3:b.parts[2]/300};
    if (typeof angle==="number") {
      const tip=layout(angle).posts.at(-1);
      row.tip_depth_m=c.level-surveyed(...tip);
    }
    if (seasonal && a) {
      const line = layout(angle==="main"?null:angle);
      const bands = zones(flow,line.posts,line.main,saved.step_m);
      row.break_band=bands[0]?.band||0;
      row.extension_band=bands.find(b=>b.ext)?.band||0;
    }
    if (mode==="loads" && a) {
      const deg=angle==="main"?null:angle;
      const forces=scenarioPeaks(run.assumptions,layout(deg),{...localFlow(north),...a},drift.forcing(deg));
      assert(!forces.error && Number.isFinite(forces.net) && Number.isFinite(forces.drift));
      for(const [key,val] of Object.entries(forces.peaks)){
        assert(val.id && Number.isFinite(val.force));
        row[key.replace("_N","_kN")]=val.force/1000;
        row[key.replace("_N","_leg")]=val.id;
      }
      if(seasonal) {
        const line=layout(deg);
        const hinge=line.legs.flatMap((l,j)=>l.node===line.main-1?[j]:[]);
        assert.equal(hinge.length,2);
        row.hinge_anchor_kN=Math.max(...hinge.map(j=>forces.byLeg.anchor_N[j]))/1000;
        row.hinge_eye_kN=Math.max(...hinge.map(j=>forces.byLeg.tension_N[j]))/1000;
      }
      Object.assign(row,{net_kN:forces.net/1000,cycle_drift_m:forces.drift,possible_grounding:forces.grounding});
    }
    return row;
  };
  const result=[measure("open",bare),measure("main",check()),...angles.map(a=>measure(a,check(a)))];
  fs.writeFileSync(path+".tmp",JSON.stringify({case:c,result}));
  fs.renameSync(path+".tmp",path);
  console.log(c.id, Math.round((Date.now()-started)/1000), result[0].entry_m3.toFixed(1),
    result[1].beach_m3.toFixed(1),Math.min(...result.slice(2).map(r=>r.beach_m3)).toFixed(1));
}
