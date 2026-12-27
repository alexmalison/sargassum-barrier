# Field measurements for Half Moon Bay

## First priority — what rounds the tip?

Collect simultaneous water level, surface velocity and tracks of real mats. The aim is to explain which paths bring weed into the bay and when the same extension moves weed onto the headland. Start with the installed geometry. Save the original files in `data/incoming` and keep the time zone, clock offsets, instrument height or depth, uncertainty and calibration with each series.

1. **Locate the opening.** Survey the hinge, tip, actual barrier curve, gap to the headland, nearest submerged crest and the channel across the gap. Record WGS84 longitude then latitude, measured net draft and freeboard, and bed elevations relative to the same benchmark as the water-level logger. Repeat tip fixes at high and low water and under load. Photograph slack panels, submerged tops and gaps between panels.
2. **Measure current and level together.** Ideally log currents just seaward of the hinge, at the tip, through the gap and on the bay side. If there is one meter, prioritize the gap and use concurrent surface tracks upstream. Record east and north components in m/s near the surface and near skirt depth, with sensor depths. Use a benchmarked water-level recorder in the bay and, if available, a second recorder offshore to distinguish wave setup from common changes in level. Retain raw data, atmospheric corrections and one-minute averages. Aim for a month covering spring and neap tides, including quiet and energetic days.
3. **Follow individual mats.** Use a stable overhead view with surveyed control points and both faces of the net in frame, including the tip and headland. Record continuous time-stamped passes of 20–30 minutes or longer, repeated on rising and falling water and near high and low water. Track identifiable patches every 5–10 s from upstream through first contact to their last visible position. Mark slide distance and time, arrest, release, passage around the tip, passage across the barrier, stranding or loss of view. Only label an underpass or overtopping if visible. Pair mat tracks with low-windage surface drifters where feasible.
4. **Quantify supply.** At a fixed upstream transect record mat speed, covered width, patch area, thickness and representative drained wet kg per m² using the same drainage procedure. Repeat photos of the held band every 10 m of net. Log collection, cleaning and beach deposition by section and time. A count of small fragments and a count of large rafts represent different amounts.
5. **Record forcing.** Collect concurrent local wind speed, gusts, height and direction, significant wave height, period, wave direction and breaking location on both sides of the reef. Keep raw wave bursts and the instrument's period convention. Give wind and wave directions **from** and current direction **towards**, in degrees clockwise from true north. Synchronize everything to UTC.

### HMB Fortuna wind exposure

The Fortuna PLAYA camera faces southeast (135°). The owner reports one palm to the right when facing out to sea. From near the wind sensor, record the compass bearings to the left and right edges of the palm crown. Indicate true or magnetic north. Estimate the distance to the trunk and whether the fronds reach above the sensor. Confirm what the [reported 5 m height](model.md#hmb-fortuna-wind-observations) is measured from.

After converting bearings to true north, flag winds **from** the crown’s direction for comparison with winds from clear sectors. Keep the original readings. Check for repeatable changes in speed, direction or gusts before applying any correction.

If a second wind sensor is available at the barrier, compare simultaneous readings over the same averaging intervals. Record both mounting heights. Check speed and direction differences separately for winds arriving over water and winds arriving over land. Keep gusts separate from mean speeds.

### Fortuna offshore patch

When the offshore streak on the right reappears, save a continuous 20–30 minute clip with the Fortuna camera fixed. Include formation or dispersal if possible. Verify the camera time against local time and keep a comparable clip when the patch is absent. Preserve the original resolution and zoom.

1. Check for camera motion against fixed landmarks. Mark both patch ends and the center once a minute, separately from the weed at the waterline.
2. Follow a few recognizable clumps inside and just outside the patch every 5–10 seconds. Note whether they stay, cross the patch or leave along its edge. End a track if the clump becomes unrecognizable. Use image coordinates until landmarks or a simultaneous georeferenced drone view establish a scale on the water.
3. Match the clips to local wind, current on both sides of the patch if available, tide stage and reef breaking. Note when material leaves and which way it travels relative to the planned extension. Compare with the [uniform drift check](model.md#recurring-offshore-patch-at-fortuna).

## Second priority — what carries the load?

Use the [field register](../data/templates/README.md) to distinguish a surface GPS mark from a verified bottom anchor. Verify the as-installed chain and rope lengths, pretensions, seabed and anchor type, buoy displacement, bridle lengths, net condition, repairs, abrasion and wet force–extension curves. Obtain documented working limits and directional holding tests for the actual installation.

Have a qualified mooring team plan instrumentation. Prioritize the hinge pair (candidate IDs 32 and 63), tip pair (40 and 67), an adjacent leg and a main-span comparison. Synchronize calibrated load cells, wave and current instruments, and video of eye motion and net immersion. Keep raw dynamic loads, instrument range, sampling frequency, anti-aliasing details and any clipping. Choose bandwidth with the instrumentation engineer to resolve snap events. Record the exact point of measurement. Eye rope tension, each bridle branch, bed force and the two longitudinal ropes require separate comparisons. A load at one location cannot verify all of them.

## How to use the records

- First check the water model against current direction, speeds, breaking locations and the difference in level across the reef. Compare matched wind and wave conditions on flood and ebb. Estimate any repeatable tidal component from the current records after accounting for wind and waves. Never infer it from the tidal range alone or add it again to measured total current.
- Fit mat motion away from the barrier first. Use relative velocity between mats and the water to estimate windage. Then fit sliding and retention using contacts. Compare mass around the tip, across the net and deposited on the beach separately. Report untracked mass and timing errors.
- Reserve complete days and independent high-load events for checking. Compare predicted and observed peak forces, repeated cycles and time spent near high loads at each instrument. Test multiple extension angles against the same incoming supply. An angle that temporarily stores more weed can look effective for a short interval and release it later.
- Establish removal criteria separately with the responsible marine engineer. Include verified capacities, condition, fatigue, breaking-wave and snap loads, uncertainty in forecasts, and the actual time needed to mobilize and recover the barrier. The viewer estimates forces for comparison and provides no clearance to operate.
