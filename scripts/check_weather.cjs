// Check paired UTC records, viewer packaging and wind to wave estimates offline.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {hourly:w} = require("../data/metocean/2024-25-era5.json");
const {hourly:s} = require("../data/metocean/2024-25-mfwam.json");
const src = fs.readFileSync("src/barrier/three/weather.js","utf8");
const page = fs.readFileSync("reports/three.html","utf8");
assert(page.includes(src));
const packed = JSON.parse(page.match(/const windArchive = waveArchive\((.+)\);/)[1]);
for(const [key,values] of Object.entries(packed)) {
  assert.deepEqual(values,w[key]||s[key]);
  assert.equal(values.length,17544);
  assert(values.every(Number.isFinite));
}
const {waveArchive,hourStamp,hourIndex} = new Function(src+";return {waveArchive,hourStamp,hourIndex}")();
const model = waveArchive(packed);
assert.deepEqual(w.time,s.time);
assert.deepEqual(w.time,Array.from({length:17544},(_,i)=>hourStamp(i)));
assert.equal(w.time.filter((_,i)=>model.valid(i)).length,16712);
assert(!model.valid(-1) && !model.valid(17544));
assert.deepEqual(model.read(hourIndex("2024-06-18T03:00")),
  {speed:11.2,direction:127,height:2.6,period:7.75,from:125});
const config = {trend:"steady",duration:12,custom:false,swell:0.8,seconds:7,bearing:125};
const estimate = (speed,from,opts={}) => model.estimate(speed,from,{...config,...opts});
const base = estimate(8,135);
assert(base.low<base.height && base.height<base.high && !base.weak);
assert(estimate(10,135).height>base.height);
assert(estimate(8,0).height<base.height);
assert(estimate(25,135).weak);
assert.deepEqual(estimate(6,0),estimate(6,360));
assert.notEqual(estimate(8,135,{duration:48}).height,base.height);
assert(estimate(8,135,{trend:"falling"}).height>estimate(8,135,{trend:"rising"}).height);
const zero = estimate(0,0,{custom:true,swell:0});
assert(Number.isFinite(zero.period));
const replacement = estimate(8,135,{custom:true,swell:2});
assert(replacement.height>=2 && replacement.height<3);
assert(replacement.from>=87 && replacement.from<=167);
console.log("Paired 2024–25 hours, wind histories and swell replacement verified.");
