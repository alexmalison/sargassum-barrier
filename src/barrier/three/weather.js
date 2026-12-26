// Archive bins are hourly UTC. Directions are meteorological bearings FROM.
// Only use waves within the directional aperture of the shoreward solver.
const firstHour = Date.UTC(2024, 0, 1);
const hourStamp = i => new Date(firstHour + i * 3600000).toISOString().slice(0, 16);
const hourIndex = stamp => (Date.parse(stamp + "Z") - firstHour) / 3600000;
const inBaySector = from => from >= 87 && from <= 167;
function waveArchive(data) {
  const count = data.wave_height.length;
  const valid = i => Number.isInteger(i) && i >= 0 && i < count && inBaySector(data.wave_direction[i]);
  const read = i => ({
    speed: data.wind_speed_10m[i], direction: data.wind_direction_10m[i],
    height: data.wave_height[i], period: data.wave_period[i], from: data.wave_direction[i],
  });
  const rad = Math.PI / 180;
  // Integrate both components so that averaging across north is well defined.
  const x = new Float64Array(count+1), y = new Float64Array(count+1);
  const u = new Float64Array(count), v = new Float64Array(count);
  for (let i = 0; i < count; i++) {
    u[i] = data.wind_speed_10m[i] * Math.sin(rad*data.wind_direction_10m[i]);
    v[i] = data.wind_speed_10m[i] * Math.cos(rad*data.wind_direction_10m[i]);
    x[i+1] = x[i]+u[i];
    y[i+1] = y[i]+v[i];
  }
  function estimate(speed, direction, { duration, trend, custom, swell, seconds, bearing }) {
    const east = Math.sin(rad*direction), north = Math.cos(rad*direction);
    // Idealized earlier vector over the selected duration. The three histories
    // ramp from calm, stay steady, or ease from 5 m/s above the present speed.
    const delta = trend === "rising" ? -speed : trend === "falling" ? 5 : 0;
    const candidates = [];
    for (let i = duration; i < count; i++) {
      if (!valid(i)) continue;
      const distance = (u[i]-east*speed)**2 + (v[i]-north*speed)**2;
      const prior = length => {
        const target = speed + delta*(length+1)/(2*duration);
        return ((x[i]-x[i-length])/length-east*target)**2 +
          ((y[i]-y[i-length])/length-north*target)**2;
      };
      const score = distance + (prior(duration) + prior(Math.ceil(duration/2)))/2;
      candidates.push({ i, score, distance });
    }
    candidates.sort((a,b)=>a.score-b.score);
    const matches = candidates.slice(0,100);
    let total = 0;
    for (const m of matches) {
      const i = m.i;
      m.weight = 1/(0.5+m.score);
      total += m.weight;
      if (!custom) Object.assign(m,read(i));
      else {
        // Replace the swell, never add a second swell to the combined height.
        const a = data.wind_wave_height[i]**2, b = swell**2;
        const d = data.wind_wave_direction[i]*rad;
        const xx = a*Math.sin(d)+b*Math.sin(bearing*rad);
        const yy = a*Math.cos(d)+b*Math.cos(bearing*rad);
        m.height = Math.sqrt(a+b);
        m.period = a+b ? (a*data.wind_wave_period[i]+b*seconds)/(a+b) : seconds;
        m.from = a+b ? (Math.atan2(xx,yy)/rad+360)%360 : bearing;
      }
    }
    // Central scenario and spread of nearby weather, not a forecast interval.
    const mean = fn => matches.reduce((s,m)=>s+m.weight*fn(m),0)/total;
    const directionMean = Math.atan2(mean(m=>Math.sin(m.from*rad)*m.height**2),
      mean(m=>Math.cos(m.from*rad)*m.height**2))/rad;
    const ordered = matches.slice().sort((a,b)=>a.height-b.height);
    const quantile = p => {
      let left = total*p;
      return ordered.find(m=>(left-=m.weight)<=0).height;
    };
    const height = +mean(m=>m.height).toFixed(2);
    const raw = height ? Math.round((directionMean+360)%360) : bearing;
    const from = Math.max(87, Math.min(167,raw));
    const weak = Math.sqrt(mean(m=>m.score)/2)>2 || Math.sqrt(matches[0].distance)>2;
    return {height, from, period:+mean(m=>m.period).toFixed(2), weak,
      clipped:from!==raw, low:quantile(0.1), high:quantile(0.9)};
  }
  return { read, valid, count, estimate };
}
