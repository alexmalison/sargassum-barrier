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

async function checkFeed() {
  const {readFileSync} = require("node:fs");
  const {fortunaWind, fortunaClient} = new Function(
    readFileSync("src/barrier/three/forecast.js","utf8") +
    "\nreturn {fortunaWind,fortunaClient};")();
  const sample = read({windspeedmph:0,winddir:309,windgustmph:0});
  assert.deepEqual(fortunaWind(sample, now),{observed:now,speed:0,direction:309,gust:0});
  assert.equal(fortunaWind({...sample,speed_mps:null},now),null);
  assert.equal(fortunaWind({...sample,from_deg:500},now),null);
  assert.equal(fortunaWind(sample, now-60001),null);
  let clock=now, calls=0, fail=false;
  const client = fortunaClient(()=>{},async () => {
    calls++;
    if (fail) throw Error();
    return {ok:true,json:async()=>({...sample})};
  },()=>clock);
  try {
    await Promise.all([client.refresh(),client.refresh()]);
    assert.equal(calls,1);
    assert.equal(client.state().wind.speed,0);
    clock+=120000;
    fail=true;
    await client.refresh();
    assert.equal(calls,2);
    assert.equal(client.state().wind.observed,now);
    clock=now+900000;
    assert.equal(client.state().wind,null);
    fail=false;
    sample.observed_ms=clock;
    await client.refresh();
    assert.equal(client.state().wind.observed,clock);
    sample.observed_ms=now;
    await client.refresh(true);
    assert.equal(client.state().wind.observed,clock);
    const pending=client.refresh(true);
    client.stop();
    await pending;
    assert.equal(client.state().wind,null);
    console.log("Station polling, expiry, delayed responses and recovery passed");
  } finally { client.stop(); }
}
checkFeed().catch(e=>{console.error(e);process.exitCode=1;});
