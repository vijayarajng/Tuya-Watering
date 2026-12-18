# Tuya Watering

Home Assistant controller for a LocalTuya watering device. LocalTuya keeps the LAN connection. This integration decides when one duration write is allowed.

Changing the duration or the interval stores the new value and moves the next run. It does not write the device. A run writes the run-duration number (DP 56) once. That write is what starts the pump.

## Install

<!-- ha-marketplace:exclude-start -->
### HACS (recommended)

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=vijayarajng&repository=Tuya-Watering&category=integration)

1. In HACS, open the top-right menu > **Custom repositories**, add
   `https://github.com/vijayarajng/Tuya-Watering` with type **Integration**
   (or use the button above).
2. Find **Tuya Watering** in HACS and select **Download**.
3. Restart Home Assistant.

Updates appear in HACS like any other integration. After updating, restart Home Assistant. Existing entries and entity IDs are preserved.

### Manual (fallback)

Use this if you do not use HACS.

1. Download the Source code ZIP from the
   [latest release](https://github.com/vijayarajng/Tuya-Watering/releases/latest)
   and extract it.
2. Copy its `custom_components/tuya_watering` folder to
   `config/custom_components/tuya_watering`, replacing any existing copy.
3. Restart Home Assistant.

Do not install the same copy through both HACS and a manual copy.
<!-- ha-marketplace:exclude-end -->

### First setup

Settings > Devices & services > Add Integration > **Tuya Watering**. Select the LocalTuya number for run duration (DP 56), then set the duration in seconds and the interval in hours.

On the LocalTuya device, for operating mode (DP 2), run duration (DP 56), and run interval (DP 101):

- Restore on reconnect: off
- Passive entity: off
- Default value: empty
- Reset DPIDs: empty

Leave operating mode on **manual**. Changing mode starts the pump, and this integration never writes it.

## Behavior

- **Water now** is a button on this device. One press writes DP 56 once, using the duration stored here. The button stays unavailable until that duration has elapsed, plus one extra second, so a second press does not send another write.
- **Manual run restarts the interval** is on by default. With a 12 hour interval, a manual run 8 hours in moves the next automatic run to 12 hours after that press. Turn the switch off to leave the existing automatic time in place, which in that example would still be 4 hours later. A run started by the interval schedules the next one a full interval after itself. A run started by the lower moisture limit leaves the existing automatic time in place. Flipping the switch does not start the pump.
- The first automatic run is one interval after you add the integration. Adding it does not water.
- A Home Assistant restart or a LocalTuya reconnect arms the existing next-run time again. It waters only when that time has passed.
- If a due run finds the duration entity unavailable, it retries every 5 minutes. The next-run time stays put until a write succeeds.
- **Watering** turns on when a run starts and stays on for the configured duration. The device has no running-state datapoint, so this is the estimated window, not pump feedback.
- **Watering remaining** is the seconds left in that duration. It starts with the run, updates every second, and is unknown when the duration ends.
- A moisture sensor is optional. With one selected, a fresh reading at or below the lower limit starts a run. The same number can start that run again after the settle time if it is still at or below the lower limit. The interval still waters when it elapses if a fresh reading is below the upper limit, and skips that run when the reading is at or above the upper limit. A value restored at startup is ignored until the sensor publishes again. While the sensor is unavailable, the interval waits.
- **Settle time** is minutes after any run during which the lower limit cannot start a run. The default is 60. When that time ends, the current reading is checked once. If it is still at or below the lower limit, one run starts. **Water now** is not held back by this wait. The interval timer is not blocked by it either.

Leave the moisture sensor empty to keep the interval as the only automatic trigger. The default limits are 40% and 80% and do nothing until a sensor is selected.

Use the duration and interval numbers on this integration's device. Leave the LocalTuya duration, interval, and mode entities alone. Writing any of them starts the pump.

## Dashboard

```yaml
type: button
name: Water now
icon: mdi:watering-can
tap_action:
  action: perform-action
  perform_action: button.press
  target:
    entity_id: button.watering_water_now
```

Replace the entity id with the Water now button from the device page.
