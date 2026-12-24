# Changelog

## 1.5.1
- Fix an "Unexpected error fetching … data" (`AttributeError: 'NoneType' object has no attribute 'write'`) logged when the recorder drops the connection while a request is waiting, e.g. during its nightly auto-reboot. The integration now treats it as a normal disconnect and reconnects quietly.

## 1.5.0
- *Last start* sensor: the newest start/reboot entry from the recorder's event log (read-only, scanned every 6 hours).
- Diagnostics include a summary of the event log (entry types and the newest 60 entries, IP addresses masked).

## 1.4.1
- *Last boot* replaced by *Total running time* (the recorder's DeviceRunTime is a lifetime counter, not uptime). Shown as years, months, days, hours and minutes, recalculated once a day. The old entity is removed.

## 1.4.0
- Integration icon (`brand/icon.png`) shown in Home Assistant and the Marketplace.
- PTZ: a *PTZ* switch on every channel. When on, the channel gets buttons (up, down, left, right, zoom in/out, focus near/far, presets 1–4) and *PTZ speed* / *PTZ move time* settings. Turning it off removes them.
- Saving the options no longer drops settings made with entities (PTZ switches).

## 1.3.1
- Diagnostics (*Download diagnostics*): read-only dump of the recorder's encoding and IP-channel configuration, with passwords, IP addresses and serial numbers redacted. Helps add support for more devices.

## 1.3.0
- Read-only sensors *Resolution – main stream* / *Resolution – sub stream* per channel (FPS, bitrate, codec, bitrate control, quality and GOP as attributes). Option to turn them off. The integration never writes encoding settings.

## 1.2.0
- Options *Camera – main stream* and *Camera – sub stream*: choose one or both; with both, every channel gets a second camera `camera.<channel>_sub`. Replaces the single main/extra stream selector (old setting is migrated).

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
