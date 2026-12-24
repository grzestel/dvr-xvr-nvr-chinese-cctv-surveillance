# DVR/XVR/NVR Chinese CCTV Surveillance for Home Assistant

[![Marketplace](https://img.shields.io/badge/Home%20Assistant-Marketplace-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![Validate](https://github.com/grzestel/dvr-xvr-nvr-chinese-cctv-surveillance/actions/workflows/validate.yml/badge.svg)](https://github.com/grzestel/dvr-xvr-nvr-chinese-cctv-surveillance/actions/workflows/validate.yml)
[![GitHub Release](https://img.shields.io/github/v/release/grzestel/dvr-xvr-nvr-chinese-cctv-surveillance)](https://github.com/grzestel/dvr-xvr-nvr-chinese-cctv-surveillance/releases)

🇵🇱 [Polska wersja README](README.pl.md)

Native Home Assistant integration for XiongMai **"Sofia"** DVRs, NVRs and IP cameras (XMEye / CMS / DVRIP protocol, port **34567**). It talks to the device directly — no Perl, MQTT or separate alarm server. The protocol implementation is a Python/asyncio port of [sofiactl](https://github.com/667bdrm/sofiactl).

<p align="center"><img src="docs/images/recorder.png" alt="Illustration of a small CCTV recorder (DVR/NVR) with VGA, HDMI, RJ45, USB and DC 12V ports" width="600"></p>

> [!NOTE]
> **Based on [sofiactl](https://gitlab.com/667bdrm/sofiactl) by 667bdrm** ([GitLab](https://gitlab.com/667bdrm/sofiactl), [GitHub mirror](https://github.com/667bdrm/sofiactl)).
> All protocol knowledge used here — packet format, the Sofia MD5 password hash, message IDs, error codes, alarm, snapshot, PTZ, reboot and time-sync commands — comes from that project. This integration is a Python/asyncio port of it for Home Assistant. Thank you to the original author and the sofiactl contributors!

## Features

| Entity | Description |
|---|---|
| `camera` (per channel) | Snapshot (OPSNAP, falls back to an RTSP frame) and RTSP live stream |
| `binary_sensor` Motion | Instant **push** alarms from the recorder, polling fallback |
| `binary_sensor` Human detected | Optional |
| `binary_sensor` Video loss | Optional |
| `binary_sensor` Recording | Optional |
| `sensor` Disk capacity / free / used | Diagnostic, created only if a disk is reported |
| `sensor` Last start | Diagnostic: newest start/reboot entry from the recorder's event log (scanned every 6 hours, last 365 days). Empty if the log has no such entry |
| `sensor` Total running time | Diagnostic: total running time reported by the recorder, e.g. `4 years 3 months 2 days 18 hours 30 minutes`; recalculated once a day; years/months/days/hours/minutes and total days as attributes |
| `sensor` Resolution – main / sub stream (per channel) | Diagnostic, **read-only**: resolution as state; FPS, bitrate, codec, bitrate control, quality, GOP as attributes |
| `button` Restart / Sync time | |
| `switch` PTZ (per channel) | Turns PTZ controls on for that channel (off by default) |
| `button` PTZ up/down/left/right, zoom in/out, focus, presets 1–4 | Only for channels with the PTZ switch on |
| `number` PTZ speed (1–8), PTZ move time (s) | Used by the PTZ buttons |

- Each channel of a multi-channel recorder is its own device, named after the channel title set on the DVR.
- Event **`sofia_dvr_alarm`** is fired for every alarm the device sends (`channel`, `event`, `status`, `start_time`, `raw`).
- **PTZ**: turn on the *PTZ* switch of a channel to get control buttons and speed/move-time settings for it; service **`sofia_dvr.ptz`** for automations (pan/tilt/zoom/focus/iris and presets).
- Config flow, re-authentication, reconfigure, options flow; Polish and English translations.
- Dangerous sofiactl commands (format storage, config import, firmware upgrade, telnet, ConfigSet) are intentionally **not** exposed.

## What's new

**1.5.1** – fixes an *Unexpected error fetching … data* log entry when the recorder drops the connection mid-request (e.g. nightly auto-reboot); it now reconnects quietly.

**1.5.0**
- New **Last start** sensor: the date of the recorder's last start/reboot, read from its event log (read-only, scanned every 6 hours, last 365 days).
- **Diagnostics** include a summary of the event log (entry types and the newest 60 entries, IP addresses masked).

**1.4.1** – *Total running time* sensor (years, months, days, hours, minutes; recalculated daily) replaces the old uptime-based *Last boot*.

**1.4.0** – PTZ switch per channel with control buttons and speed/move-time settings; integration icon.

Full history: [CHANGELOG.md](CHANGELOG.md).

## Everything you can do – what and where

### Channel names
- **From the recorder:** each channel gets the title set on the DVR/NVR (e.g. `D07`, `Gate`); a channel without a title is called **Channel N**.
- **Rename on the recorder** (its menu, web page, CMS or XMEye): the integration picks the new name up on its next connection (e.g. after restarting HA or reloading the integration).
- **Rename only in Home Assistant:** Settings → Devices & services → channel device → pencil icon. The name on the recorder stays the same; HA offers to rename the entity IDs too.
- The integration **never writes** names to the recorder.

### Video and streams (Configure)
- **Camera – main stream** (on by default): high-quality camera per channel, `camera.<channel>`.
- **Camera – sub stream** (off by default): low-quality camera, `camera.<channel>_sub`. Select both for two cameras per channel (e.g. sub on dashboards, main for notification snapshots or Frigate). At least one must be selected.
- **Enable RTSP video stream:** live video; when off, only snapshots are available.
- **RTSP port:** 554 by default.
- **RTSP URL template:** shared by all channels; the integration fills in the recorder address, port, username, password, channel number and stream (placeholders in curly braces: host, port, username, password, channel – 1-based, channel0 – 0-based, stream – 0 main, 1 sub). Change it only if your recorder uses a different URL format.
- **Snapshots:** taken directly from the recorder (OPSNAP); if the firmware does not support it, a frame is grabbed from the RTSP stream.

### Stream parameters (read-only)
- Option **Stream resolution sensors** (on by default) adds **Resolution – main stream** and **Resolution – sub stream** sensors to every channel (Diagnostic).
- Attributes: `fps`, `bitrate_kbps`, `codec` (H.264/H.265), `bitrate_control` (CBR/VBR), quality, GOP, video/audio enabled.
- Refreshed every 10 minutes. The integration **never changes** these settings – change the resolution on the recorder or the IP camera.
- Some NVRs don't report these values for IP channels; then the sensors are not created.

### Motion and alarms (Configure)
- **Motion sensors** (on by default): `binary_sensor.<channel>_motion`.
- **Alarm push from the recorder** (on by default): instant motion reported by the recorder. Turn off if it sends bad alarms.
- **Motion polling without push:** how often to poll motion when push is unavailable or off (5 s by default, 0 = off).
- **Human detection, video loss, recording sensors:** off by default, each type can be turned on separately. Human detection needs alarm push.
- **`sofia_dvr_alarm` event** for every alarm from the recorder (channel, event type, Start/Stop, time) – use it for other alarm types in automations.
- Motion clears automatically after 5 minutes if the recorder never sends "Stop".

### PTZ
- **PTZ switch** on every channel (channel's Configuration section, off by default).
- When on, the channel gets buttons: **up, down, left, right, zoom in, zoom out, presets 1–4**, plus **focus near/far** (disabled in the entity registry by default).
- **PTZ speed** (1–8) and **PTZ move time** (seconds per press) settings, kept across restarts.
- Service **`sofia_dvr.ptz`** for automations: all directions incl. diagonals, zoom, focus, iris, go to / set / clear preset.

### Recorder
- **Disk capacity / free / used** (when a disk is present) and **Total running time** (recalculated once a day).
- **Restart** and **Sync time** buttons (sets the recorder clock to HA time).
- Every channel is a separate device connected via the recorder.

### Connection and diagnostics
- **Reconfigure:** change address, port, username or password without removing the integration.
- **Re-authentication:** HA asks for a new password when the recorder rejects it.
- Automatic reconnect when the connection drops.
- **Download diagnostics:** read-only dump of the recorder's encoding and IP-channel settings, with passwords, IPs and serial numbers redacted. Attach it to an issue when something does not work.

### What the integration intentionally does not do
- It does not change resolution, bitrate, channel names or any other recorder configuration (writing configuration can break the recorder's settings).
- No storage formatting, config import, firmware upgrade or telnet.
- No playback of recordings stored on the recorder.

## Cheap Chinese DVRs, NVRs and IP cameras on HiSilicon chips (XiongMai Sofia)

### ✅ Tested with this integration

| Device | Manufacturer | Type | Firmware | Verified |
|---|---|---|---|---|
| NBD8008R-PL | SMAR | NVR, 16 IP channels | V4.03.R11.345B1202.12001.130000.0000000 | Login, 16 channels with names from the NVR, main and sub stream cameras (live view and snapshots), motion sensors, PTZ control, disk sensors, total running time, last start from the event log (Home Assistant 2026.12) |
| AHB7008T-MHV2 | SMAR | Hybrid DVR (HVR), 8 analog/AHD channels | V4.02.R11.00000140.12201.131100.00000 | Login, 8 channels, main and sub stream cameras, instant motion (alarm push), stream resolution sensors (e.g. 1080P / 720P / 650TVL main, CIF sub, with FPS and codec), disk sensors, total running time, last start from the event log (Home Assistant 2026.12) |

Stream resolution sensors are not available on the NBD8008R-PL (the NVR does not store encoding settings of its IP cameras); on the AHB7008T-MHV2 they work. PTZ has not been tested on the AHB7008T-MHV2.

### ✅ Tested with sofiactl

Hardware listed as tested in [sofiactl](https://github.com/667bdrm/sofiactl#tested-hardware) by its author. These were tested with sofiactl, not with this integration — but they use the same protocol, so they should work.

| Device | Type | XiongMai board / firmware | Link |
|---|---|---|---|
| HJCCTV HJ-H4808BW | Hybrid DVR/NVR, 8 ch | Hi3520, MBD6304T | [AliExpress](http://www.aliexpress.com/item/Hybird-NVR-8chs-H-264DVR-8chs-onvif-2-3-Economical-DVR-8ch-Video-4-AUDIO-AND/1918734952.html) |
| PBFZ TCV-UTH200 | IP camera, 2 MP | Hi3518, 50H20L_S39 | [AliExpress](http://www.aliexpress.com/item/Free-shipping-2014-NEW-IP-camera-CCTV-2-0MP-HD-1080P-IP-Network-Security-CCTV-Waterproof/1958962188.html) |
| SANNCE 4CH 1080P PoE NVR | NVR, 4 ch PoE | NBD6904T-F | [Amazon UK](https://www.amazon.co.uk/gp/product/B017DCMB22) |
| 3516EV200 + SC4239P module | IP camera module | IVG85HF30PS-S | [AliExpress](https://www.aliexpress.com/item/4000062673175.html) |
| Sony IMX307 + 3516EV200 module | IP camera module | IVG-85HF20PYA-S | [AliExpress](https://www.aliexpress.com/item/32961415959.html) |
| USAFEQLO USA-IPT-Y307/335 | IP camera | NRW4X-5274P-5X, XM530_80X50_8M | [AliExpress](http://www.aliexpress.com/item/4000078604009.html) |
| GS-2AD178WTCMF / GS-2AD21WTC | IP camera | 50X20-WG, XM530_50X20-WG_8M | [AliExpress](https://www.aliexpress.com/item/4001221668994.html) |
| ANBIUX 3MP Outdoor IP Camera | IP camera, 3 MP | R80X30-PQL, XM530_R80X30-PQL_8M | [AliExpress](https://www.aliexpress.com/item/4000669887458.html) |

In general, any device that works with the **XMEye** / **iCSee** app or **CMS** software and answers on TCP port **34567** is likely supported. Many no-name recorders and cameras sold on AliExpress, Allegro or Amazon are XiongMai inside.

### ⚠️ Not tested — likely compatible

**None of the devices below have been tested with this integration or with sofiactl.** They are XiongMai hardware mentioned by related projects and security reports, so they very likely speak the same Sofia protocol — but there is no guarantee. If you try one, please report the result in an issue.

| Model / board | Type | Where it is mentioned | Status |
|---|---|---|---|
| NBD6804T-F (Hi3520DV200) | DVR | Verified with [python-dvr](https://github.com/OpenIPC/python-dvr) | ⚠️ Not tested |
| NBD6808T-PL | NVR | XiongMai NVR named in [CVE-2022-45045](https://www.speedguide.net/port.php?port=34567) | ⚠️ Not tested |
| HI3516EV300_85H50AI | IP camera board | Example output in [python-dvr](https://github.com/OpenIPC/python-dvr) | ⚠️ Not tested |
| HI3516CV300 | IP camera board | Firmware example in [python-dvr](https://github.com/OpenIPC/python-dvr) | ⚠️ Not tested |
| GK7201V200 | IP camera board (Goke) | Firmware build mentioned in [python-dvr](https://github.com/OpenIPC/python-dvr) | ⚠️ Not tested |
| IVG-HP200S-SE / -AE, IVG-HP201Y-SE / -AE, IVG-HP203Y-SE / -AE, IVG-HP500NR-AE | Smart analysis camera modules | XiongMai firmware list ([securitycamcenter.com](https://securitycamcenter.com/?p=5280)) | ⚠️ Not tested |
| IPG-53M10F-B | Panoramic camera module | XiongMai firmware list ([securitycamcenter.com](https://securitycamcenter.com/?p=5280)) | ⚠️ Not tested |

**OEM brands** — according to [SEC Consult](https://sec-consult.com/blog/detail/millions-of-xiongmai-video-surveillance-devices-can-be-hacked-via-cloud-feature-xmeye-p2p-cloud), these vendors sell XiongMai hardware under their own name (⚠️ **not tested**, and not every product of these brands is XiongMai inside):

9Trading, Abowone, AHWVSE, ANRAN, ASECAM, Autoeye, AZISHN, A-ZONE, BESDER / BESDERSEC, BESSKY, Bestmo, BFMore, BOAVISION, BULWARK, CANAVIS, CWH, DAGRO, datocctv, DEFEWAY, digoo, DiySecurityCameraWorld, DONPHIA, ENKLOV, ESAMACT, ESCAM, EVTEVISION, Fayele, FLOUREON, Funi, GADINAN, GARUNK, HAMROL, HAMROLTE, Highfly, Hiseeu, HISVISION, HMQC, IHOMEGUARD, ISSEUSEE, iTooner, JENNOV, Jooan, Jshida, JUESENWDM, JUFENG, JZTEK, KERUI, KKMOON, KONLEN, Kopda, Lenyes, LESHP, LEVCOECAM, LINGSEE, LOOSAFE, MIEBUL, MISECU, Nextrend, OLOEY, OUERTECH, QNTSQ, SACAM, SANNCE, SANSCO, SecTec, Sifvision / sifsecurityvision, smar, SMTSEC, SSICON, SUNBA, Sunivision, Susikum, TECBOX, Techage, Techege, TianAnXun, TMEZON, TVPSii, Unique Vision, unitoptek, USAFEQLO, VOLDRELI, Westmile, Westshine, Wistino, Witrue, WNK Security Technology, WOFEA, WOSHIJIA, WUSONLUSAN, XIAO MA, XinAnX, xloongx, YiiSPO, YUCHENG, YUNSYE, zclever, zilnk, ZJUXIN, zmodo, ZRHUNTER

## Installation

### Marketplace (Home Assistant 2026.11 and newer)

This integration is not in the Marketplace catalog yet. The quickest way is the button below — it opens your Home Assistant and adds this repository to the Marketplace:

[![Open your Home Assistant and add this repository to the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=grzestel&repository=dvr-xvr-nvr-chinese-cctv-surveillance&category=integration)

Or add it by hand:

1. **Settings → Marketplace**
2. In the upper-right corner select **Add from link**
3. GitHub link: `https://github.com/grzestel/dvr-xvr-nvr-chinese-cctv-surveillance` (or `grzestel/dvr-xvr-nvr-chinese-cctv-surveillance`) → **Add**. If asked for the type, choose **Integration**.
4. Open **DVR/XVR/NVR Chinese CCTV Surveillance** and select **Install**.
5. Go to **Settings → Devices & services → Add integration → DVR/XVR/NVR Chinese CCTV Surveillance** and enter the recorder's address, port (34567), username and password.

   <img src="docs/images/add-integration.png" alt="Add device or integration dialog: typing xvr shows DVR/XVR/NVR Chinese CCTV Surveillance with the camera icon" width="560">

   Selecting it opens the setup form:

   <img src="docs/images/config-flow.png" alt="Add recorder form: IP address, CMS port 34567, username, password, password hash MD5 (Sofia)" width="420">

   *(The form is shown in Polish; it follows your Home Assistant language.)*

> The *Add integration* button in the Configuration section only works **after** the integration is installed. Before that Home Assistant shows "This integration does not support configuration via the UI".

### HACS (Home Assistant older than 2026.11)

HACS → ⋮ → **Custom repositories** → `https://github.com/grzestel/dvr-xvr-nvr-chinese-cctv-surveillance`, type **Integration** → **Add**, then download **DVR/XVR/NVR Chinese CCTV Surveillance** and restart Home Assistant.

### Manual

Copy `custom_components/sofia_dvr` to `/config/custom_components/` and restart Home Assistant.

## Updating

1. Open **Settings → Marketplace**, open **DVR/XVR/NVR Chinese CCTV Surveillance**.
2. In the ⋮ menu select **Update information** to check GitHub right away (otherwise the Marketplace checks on its own schedule).
3. Install the update and **restart Home Assistant** — updates always need a restart.

The installed version is shown in the Marketplace (a release number, or a commit hash such as `0efe57a` when the repository has no releases). If a new feature does not appear, check there that the update was really installed.

> **For the repository owner:** once the repository has at least one release, the Marketplace installs **releases only**, not the latest code on `main`. Uploading the files is not enough. For every new version:
> 1. bump `version` in `custom_components/sofia_dvr/manifest.json` and add the changes to `CHANGELOG.md`;
> 2. push to GitHub and wait until the checks in **Actions** are green;
> 3. **Releases → Draft a new release → tag `vX.Y.Z`** (same number as in the manifest) **→ Publish release**.
>
> Only then does the Marketplace offer the update. README-only changes don't need a new release.

## Channel names and entities

- Channel names come from the recorder. A channel with a title set on the DVR/NVR (e.g. `D07`, `Gate`) gets that name; a channel without a title is called **Channel N** (`Kanał N` in Polish). Rename channels on the recorder and the integration picks the new names up on its next connection, or rename the devices in Home Assistant with the pencil icon.
- On a multi-channel recorder every channel is a separate device connected via the recorder. With default options each channel has: **Motion**, the **main stream camera** and the **PTZ** switch; plus the **sub stream camera** if enabled. Turning on PTZ for a channel adds 12 buttons and 2 settings to that channel only.
- The recorder device itself holds the disk and total running time sensors and the Restart / Sync time buttons.

## Configuration

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=sofia_dvr)

Settings → Devices & services → Add integration → **DVR/XVR/NVR Chinese CCTV Surveillance**, then enter host, port (34567), username and password (empty if the device has none). "MD5 (Sofia)" password hashing works for almost all devices.

### Options

| Option | Default | |
|---|---|---|
| Motion sensors | on | |
| Alarm push from the recorder | on | Off = motion only via polling |
| Motion polling without push | 5 s | Used when push is unavailable or off. `0` = no polling |
| Human detection sensors | off | Requires alarm push |
| Video loss sensors | off | |
| Recording sensors | off | |
| Stream resolution sensors (read-only) | on | Refreshed every 10 minutes; the integration never changes encoding settings |
| RTSP stream, port | on, 554 | |
| Camera – main stream | on | One camera per channel, high quality (`camera.<channel>`) |
| Camera – sub stream | off | Extra low-quality camera per channel (`camera.<channel>_sub`). Select both to get two cameras per channel |
| RTSP URL template | XMEye default | Placeholders: `{host} {port} {username} {password} {channel}` (1-based) `{channel0}` (0-based) `{stream}` (0 main, 1 extra) |

Disabled sensor types are removed from Home Assistant and come back with the same entity IDs when re-enabled.

## Examples

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.gate_motion
    to: "on"
actions:
  - action: notify.mobile_app_phone
    data:
      message: "Motion at the gate"
      data:
        image: /api/camera_proxy/camera.gate
```

```yaml
action: sofia_dvr.ptz
target:
  entity_id: camera.gate
data:
  command: GotoPreset   # or DirectionLeft, ZoomTile, FocusNear, ...
  preset: 2
```

#### All `sofia_dvr.ptz` commands

| Command | What it does | Uses |
|---|---|---|
| `DirectionUp` | Tilt up | `step`, `duration` |
| `DirectionDown` | Tilt down | `step`, `duration` |
| `DirectionLeft` | Pan left | `step`, `duration` |
| `DirectionRight` | Pan right | `step`, `duration` |
| `DirectionLeftUp` | Diagonal: left and up | `step`, `duration` |
| `DirectionLeftDown` | Diagonal: left and down | `step`, `duration` |
| `DirectionRightUp` | Diagonal: right and up | `step`, `duration` |
| `DirectionRightDown` | Diagonal: right and down | `step`, `duration` |
| `ZoomTile` | Zoom in (tele) | `step`, `duration` |
| `ZoomWide` | Zoom out (wide) | `step`, `duration` |
| `FocusNear` | Focus closer | `step`, `duration` |
| `FocusFar` | Focus further | `step`, `duration` |
| `IrisLarge` | Open the iris (brighter image) | `step`, `duration` |
| `IrisSmall` | Close the iris (darker image) | `step`, `duration` |
| `GotoPreset` | Move to a saved preset position | `preset` |
| `SetPreset` | Save the current position as a preset | `preset` |
| `ClearPreset` | Delete a saved preset | `preset` |

Parameters:

| Parameter | Default | Range | Meaning |
|---|---|---|---|
| `command` | – (required) | see above | What to do |
| `preset` | 0 | 0–255 | Preset number, only for `GotoPreset`, `SetPreset`, `ClearPreset` |
| `step` | 5 | 1–8 | Speed of the movement |
| `duration` | 0.5 | 0.1–10 s | How long the movement lasts before the integration sends *stop* |

Movement commands start moving, wait `duration` seconds and stop. Preset commands run once. Whether zoom, focus and iris work depends on the camera; on an NVR the channel must have a PTZ protocol set on the recorder, otherwise the service fails with *PTZ protocol not set*.

Example – save the current position as preset 3:
```yaml
action: sofia_dvr.ptz
target:
  entity_id: camera.gate
data:
  command: SetPreset
  preset: 3
```

#### More PTZ examples

Diagonal right and up, fast (speed 8) for 1.5 s:
```yaml
action: sofia_dvr.ptz
target:
  entity_id: camera.gate
data:
  command: DirectionRightUp
  step: 8
  duration: 1.5
```

Zoom in for 2 s, slowly:
```yaml
action: sofia_dvr.ptz
target:
  entity_id: camera.gate
data:
  command: ZoomTile
  step: 2
  duration: 2
```

Zoom out to the widest view (long move):
```yaml
action: sofia_dvr.ptz
target:
  entity_id: camera.gate
data:
  command: ZoomWide
  duration: 6
```

Small focus correction and a brighter image:
```yaml
- action: sofia_dvr.ptz
  target:
    entity_id: camera.gate
  data:
    command: FocusFar
    duration: 0.3
- action: sofia_dvr.ptz
  target:
    entity_id: camera.gate
  data:
    command: IrisLarge
    duration: 0.5
```

Delete preset 4:
```yaml
action: sofia_dvr.ptz
target:
  entity_id: camera.gate
data:
  command: ClearPreset
  preset: 4
```

Automation: motion at the door → PTZ camera turns to preset 2, and returns to preset 1 after 2 minutes without motion:
```yaml
alias: PTZ to the door on motion
mode: restart
triggers:
  - trigger: state
    entity_id: binary_sensor.door_motion
    to: "on"
actions:
  - action: sofia_dvr.ptz
    target:
      entity_id: camera.gate
    data:
      command: GotoPreset
      preset: 2
  - wait_for_trigger:
      - trigger: state
        entity_id: binary_sensor.door_motion
        to: "off"
        for: "00:02:00"
  - action: sofia_dvr.ptz
    target:
      entity_id: camera.gate
    data:
      command: GotoPreset
      preset: 1
```

Script: patrol presets 1–4, 20 s on each (run it e.g. at night from an automation):
```yaml
alias: PTZ patrol
mode: single
sequence:
  - repeat:
      for_each: [1, 2, 3, 4]
      sequence:
        - action: sofia_dvr.ptz
          target:
            entity_id: camera.gate
          data:
            command: GotoPreset
            preset: "{{ repeat.item }}"
        - delay: "00:00:20"
```

Automation: at 22:00 the camera returns to preset 1 (night position):
```yaml
alias: PTZ night position
triggers:
  - trigger: time
    at: "22:00:00"
actions:
  - action: sofia_dvr.ptz
    target:
      entity_id: camera.gate
    data:
      command: GotoPreset
      preset: 1
```

Dashboard button calling the service directly, without the PTZ switch (e.g. “Door” = preset 2):
```yaml
type: button
name: Door
icon: mdi:door
tap_action:
  action: perform-action
  perform_action: sofia_dvr.ptz
  target:
    entity_id: camera.gate
  data:
    command: GotoPreset
    preset: 2
```

Tap moves a little, hold moves longer:
```yaml
type: button
name: Left
icon: mdi:arrow-left-bold
tap_action:
  action: perform-action
  perform_action: sofia_dvr.ptz
  target:
    entity_id: camera.gate
  data:
    command: DirectionLeft
    duration: 0.3
hold_action:
  action: perform-action
  perform_action: sofia_dvr.ptz
  target:
    entity_id: camera.gate
  data:
    command: DirectionLeft
    duration: 2
```

## Troubleshooting

**Download diagnostics** (Settings → Devices & services → DVR/XVR/NVR Chinese CCTV Surveillance → ⋮) reads the recorder's encoding and IP-channel settings (read-only; passwords, IPs and serial numbers are redacted). Attach it to an issue when a feature does not work with your device.

```yaml
logger:
  logs:
    custom_components.sofia_dvr: debug
```

- No snapshot: some firmwares don't support OPSNAP — the integration then grabs a frame from RTSP (needs the RTSP stream enabled).
- No instant motion: check the `alarm_push` / `polling` attributes of the motion sensor. If push isn't supported, polling is used.

## Credits & license

- **Original author of the protocol implementation:** 667bdrm — [sofiactl on GitLab](https://gitlab.com/667bdrm/sofiactl) (also on [GitHub](https://github.com/667bdrm/sofiactl)), Copyright © 2014–2021 667bdrm, dual-licensed GPL-2.0 / commercial.
- sofiactl itself credits these protocol references: [mondwan/cpp-surveillance-cli](https://github.com/mondwan/cpp-surveillance-cli), [charmyin/IPCTimeLapse](https://github.com/charmyin/IPCTimeLapse), [tothi/pwn-hisilicon-dvr](https://github.com/tothi/pwn-hisilicon-dvr) (password hashing), [NeiroNx/python-dvr](https://github.com/NeiroNx/python-dvr), [OpenIPC/camerasrnd](https://github.com/OpenIPC/camerasrnd).
- This integration is a derivative work of sofiactl and is distributed under **GPL-2.0** (see [LICENSE](LICENSE) and [NOTICE](NOTICE)).

Not affiliated with XiongMai Technology.
