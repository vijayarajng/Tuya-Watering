# Changelog

## 0.1.2

- Optional moisture sensor with a lower limit, an upper limit, and a settle time in minutes.
- A new reading at or below the lower limit starts a run. Further dry readings are ignored until the settle time has passed.
- When the interval elapses, a fresh reading below the upper limit still waters. A reading at or above the upper limit skips that run.
- A moisture value restored at startup is ignored until the sensor publishes again.

## 0.1.1

- Show the integration on the Integrations page. It was registered as a helper, so Home Assistant listed the entry under Helpers instead.

## 0.1.0

- Schedule a LocalTuya watering device from Home Assistant.
- Water now writes the stored run duration once and ignores another press until that run ends.
- Manual run restarts the interval by default. The switch can leave the existing automatic time in place.
- A restart or a LocalTuya reconnect waters only when the next run time has passed.
