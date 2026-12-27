const assert = require("node:assert/strict");
const { windObservation } = require("./fortuna_wind.cjs");
const now = Date.UTC(2026,11,27);
const device = { info:{name:"HMB Fortuna"}, macAddress:"private",
  lastData:{dateutc:now, windspeedmph:10, windgustmph:15, winddir:360, tempinf:70} };
const other = { ...device, info:{name:"Half Moon Bay, Akumal"} };
const read = fields => windObservation([other,{...device,lastData:{...device.lastData,...fields}}], now);
assert.deepEqual(read({}), {observed_ms:now,speed_mps:4.47,from_deg:0,gust_mps:6.706});
assert.equal(read({windspeedmph:0}).speed_mps,0);
assert.equal(read({windgustmph:null}).gust_mps,null);
assert.equal(windObservation([other],now),null);
assert.equal(windObservation([device,device],now),null);
assert.equal(windObservation([{...device,info:{name:"HMB Fortuna, Akumal"}}],now).from_deg,0);
for (const fields of [{windspeedmph:null},{winddir:-1},{winddir:361},{winddir:null},
    {windspeedmph:80},{dateutc:now-900000},{dateutc:now+60001},{dateutc:null}])
  assert.equal(read(fields),null);
console.log("Fortuna station identity, public fields, conversion and freshness passed");
