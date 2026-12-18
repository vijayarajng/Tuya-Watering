# Changelog

## 0.1.7

- Watering remaining starts when the run starts and becomes unknown when the duration ends. Water now stays unavailable for one extra second after that.

## 0.1.6

- Watering remaining shows the seconds left in the current run and updates every second. It is empty while the pump is idle.

## 0.1.5

- After the settle time, a reading that is still at or below the lower limit starts another run even when the number has not changed.
- A lower-limit run leaves the existing automatic schedule in place. The manual-run switch applies only to Water now.

## 0.1.4

- A new dry reading that arrives during the settle time is checked once when that time ends. The same moisture number still does not start another run.
- Water now is not held back by the settle time. A second press works as soon as the run duration ends.

## 0.1.3

- A repeated report of the same moisture number does not start another run.
- If the pump cannot be written for a lower-limit run, that attempt retries without moving the interval timer.
- A due interval after startup uses a moisture report published after startup, and keeps waiting while the only value is the restored one.
- Moisture limits are ignored when the lower limit is not below the upper limit. The interval then waters on its own.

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
