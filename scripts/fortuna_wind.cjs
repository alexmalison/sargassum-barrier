// Only the scheduled publisher contacts Ambient Weather. Never serialize device
// records, request URLs or provider errors into the public feed or runner logs.
const { writeFileSync } = require("node:fs");
function windObservation(devices, now) {
  if (!Array.isArray(devices)) return null;
  const stations = devices.filter(d =>
    typeof d?.info?.name === "string" &&
    /^hmb fortuna(, akumal)?$/i.test(d.info.name.trim()));
  if (stations.length !== 1) return null;
  const {dateutc, windspeedmph, winddir, windgustmph} = stations[0].lastData ?? {};
  const valid = x => Number.isFinite(x) && x >= 0;
  const ms = mph => +(mph * 0.44704).toFixed(3);
  if (!Number.isSafeInteger(dateutc) || now - dateutc >= 900000 || dateutc > now + 60000 ||
      !valid(windspeedmph) || windspeedmph * 0.44704 > 25 ||
      !valid(winddir) || winddir > 360) return null;
  return {
    observed_ms: dateutc, speed_mps: ms(windspeedmph), from_deg: winddir % 360,
    gust_mps: valid(windgustmph) && windgustmph * 0.44704 <= 120 ? ms(windgustmph) : null,
  };
}
async function publish() {
  const {AMBIENT_API_KEY: apiKey, AMBIENT_APPLICATION_KEY: applicationKey} = process.env;
  if (!apiKey || !applicationKey) throw Error();
  const url = new URL("https://api.ambientweather.net/v1/devices");
  url.search = new URLSearchParams({apiKey, applicationKey});
  const response = await fetch(url, {redirect:"error", signal:AbortSignal.timeout(15000)});
  if (!response.ok) throw Error();
  const wind = windObservation(await response.json(), Date.now());
  if (!wind) {
    console.warn("No fresh, unambiguous HMB Fortuna observation in range. Previous sample will expire.");
    return;
  }
  writeFileSync("wind.json", JSON.stringify(wind)+"\n", {flag:"wx"});
}
if (require.main === module) publish().catch(() => {
  console.error("Station request failed. Check service availability and environment secrets.");
  process.exitCode = 1;
});
module.exports = { windObservation };
