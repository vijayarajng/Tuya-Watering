# Changelog

## 0.1.1

- Show the integration on the Integrations page. It was registered as a helper, so Home Assistant listed the entry under Helpers instead.

## 0.1.0

- Schedule a LocalTuya watering device from Home Assistant.
- Water now writes the stored run duration once and ignores another press until that run ends.
- Manual run restarts the interval by default. The switch can leave the existing automatic time in place.
- A restart or a LocalTuya reconnect waters only when the next run time has passed.
