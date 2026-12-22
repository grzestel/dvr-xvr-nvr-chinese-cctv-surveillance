# Changelog

## 1.1.2
- Fix cameras not being created on Home Assistant 2026.12+ (`via_device` is no longer accepted); channel devices are now linked to the recorder with `via_device_id`.
- Remove use of `device_registry.async_get_device` (deprecated in 2026.12).
- Credit the original sofiactl repository on GitLab.

## 1.1.1
- Fix "formatjs MISSING_VALUE" error under the RTSP URL template field in options.

## 1.1.0
- Options to enable/disable motion, alarm push, motion polling interval, human detection, video loss and recording sensors.

## 1.0.0
- First release: config flow, cameras (snapshot + RTSP), motion via alarm push, storage/uptime sensors, restart and time sync buttons, PTZ service, `sofia_dvr_alarm` event.
