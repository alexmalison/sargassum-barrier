// Hold the second year out completely. Use one fixed time per day to avoid
// counting every hour of a single storm as an independent field validation.
const fs = require("node:fs");
const {hourly:w} = require("../data/metocean/2024-25-era5.json");
const {hourly:s} = require("../data/metocean/2024-25-mfwam.json");
const {waveArchive,inBaySector} = new Function(fs.readFileSync("src/barrier/three/weather.js","utf8")+
  ";return {waveArchive,inBaySector}")();
const train=366*24;
const model=waveArchive(Object.fromEntries(Object.entries({...w,...s}).map(([k,v])=>[k,v.slice(0,train)])));
const data=[];
for(let i=train+12;i<w.time.length;i+=24) {
  if(!inBaySector(s.wave_direction[i])) continue;
  const m=model.estimate(w.wind_speed_10m[i],w.wind_direction_10m[i],{duration:12,trend:"steady",bearing:125});
  const difference=Math.abs(s.wave_direction[i]-m.from);
  data.push({hour:w.time[i],error:Math.abs(s.wave_height[i]-m.height),period:Math.abs(s.wave_period[i]-m.period),
    direction:Math.min(difference,360-difference),within:s.wave_height[i]>=m.low && s.wave_height[i]<=m.high,
    weak:m.weak,height:s.wave_height[i],prediction:m.height});
}
for(const set of [data,data.filter(x=>x.height>=1.5),data.filter(x=>x.weak)]) {
  const mean=k=>set.reduce((sum,x)=>sum+Number(x[k]),0)/set.length;
  console.log("Hours",set.length,Object.fromEntries(["error","period","direction","within","height","prediction"].map(k=>[k,+mean(k).toFixed(3)])));
}
