import asyncio
from unittest.mock import patch
import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er, device_registry as dr
from homeassistant.components.camera import async_get_image
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sofia_dvr.const import DOMAIN
from .fake_dvr import FakeDVR, JPEG


@pytest.fixture
async def dvr(socket_enabled):
    d = FakeDVR()
    await d.start()
    yield d
    await d.stop()


async def test_flow_and_setup(hass: HomeAssistant, dvr):
    with patch("homeassistant.components.ffmpeg.async_setup", return_value=True):
        assert await __import__("homeassistant.setup", fromlist=["x"]).async_setup_component(hass, "ffmpeg", {})
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert r["type"] is FlowResultType.FORM
    r2 = await hass.config_entries.flow.async_configure(r["flow_id"], {"host": "127.0.0.1", "port": dvr.port, "username": "admin", "password": "bad", "hash_type": "md5"})
    assert r2["errors"] == {"base": "invalid_auth"}
    r3 = await hass.config_entries.flow.async_configure(r["flow_id"], {"host": "127.0.0.1", "port": dvr.port, "username": "admin", "password": "", "hash_type": "md5"})
    assert r3["type"] is FlowResultType.CREATE_ENTRY, r3
    print("TITLE", r3["title"])
    await hass.async_block_till_done()
    entry = r3["result"]
    assert entry.unique_id == "abc123def"

    states = {s.entity_id: s.state for s in hass.states.async_all()}
    for k, v in sorted(states.items()):
        print(k, "=", v)
    devs = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    print("DEVICES", sorted(d.name for d in devs))
    main = [d for d in devs if d.name.startswith("MBD")][0]
    assert all(d.via_device_id == main.id for d in devs if d.id != main.id)
    assert len([e for e in states if e.startswith("camera.")]) == 4

    rt = hass.states.get("sensor.mbd6304t_127_0_0_1_total_running_time")
    print("RUNTIME", rt.state, rt.attributes)
    assert rt.state == "2 days 12 hours 0 minutes" and rt.attributes["total_days"] == 2.5
    assert hass.states.get("sensor.mbd6304t_127_0_0_1_last_boot") is None
    ls = hass.states.get("sensor.mbd6304t_127_0_0_1_last_start")
    print("LAST START", ls.state, ls.attributes)
    assert ls.attributes["log_time"] == "2026-12-20 18:30:05" and ls.attributes["log_type"] == "Reboot"
    res = hass.states.get("sensor.brama_resolution_main_stream")
    print("RES", res.state, res.attributes)
    assert res.state == "1080P" and res.attributes["fps"] == 25 and res.attributes["bitrate_kbps"] == 2048
    assert hass.states.get("sensor.brama_resolution_sub_stream").state == "D1"
    assert not any(m == 1040 for m, b in dvr.received)  # never writes config

    # motion via push
    await dvr.push_alarm(2, "VideoMotion", "Start")
    await asyncio.sleep(0.1); await hass.async_block_till_done()
    motion = [e for e in states if e.startswith("binary_sensor.") and "ruch" in e or "motion" in e]
    print("MOTION ENTITIES", motion)
    s = hass.states.get("binary_sensor.kanal_3_motion")
    print("COORD", hass.config_entries.async_entries(DOMAIN)[0].runtime_data.motion, hass.config_entries.async_entries(DOMAIN)[0].runtime_data.last_alarm, len(dvr.writers), [w.is_closing() for w in dvr.writers])
    print("ch3 motion after push:", s and s.state, s and s.attributes)
    assert s.state == "on"
    events = []
    hass.bus.async_listen("sofia_dvr_alarm", lambda e: events.append(e.data))
    await dvr.push_alarm(2, "VideoMotion", "Stop")
    await asyncio.sleep(0.1); await hass.async_block_till_done()
    assert s.entity_id and hass.states.get(s.entity_id).state == "off"
    assert events and events[0]["channel"] == 2

    cam = [e for e in states if e.startswith("camera.")][0]
    img = await async_get_image(hass, cam)
    assert img.content == JPEG

    await hass.services.async_call(DOMAIN, "ptz", {"entity_id": cam, "command": "DirectionUp", "duration": 0.1}, blocking=True)
    btn = [e for e in states if e.startswith("button.") and "sync" in e][0]
    await hass.services.async_call("button", "press", {"entity_id": btn}, blocking=True)
    names = [b.get("Name") for m, b in dvr.received]
    assert "OPPTZControl" in names and "OPTimeSetting" in names

    # connection drop -> reconnect
    for w in dvr.writers: w.close()
    await asyncio.sleep(0.2); await hass.async_block_till_done()
    coordinator = entry.runtime_data
    await coordinator.async_refresh(); await hass.async_block_till_done()
    assert coordinator.client.connected
    print("reconnect ok")

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_fallback_mode(hass: HomeAssistant, socket_enabled):
    d = FakeDVR(guard=False, snap=False, channels=1)
    await d.start()
    entry = MockConfigEntry(domain=DOMAIN, unique_id="abc123def", title="Kamera",
        data={"host": "127.0.0.1", "port": d.port, "username": "admin", "password": "", "hash_type": "md5"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    c = entry.runtime_data
    assert c.alarm_push is False and c.update_interval.total_seconds() == 5
    ids = sorted(s.entity_id for s in hass.states.async_all())
    print(ids)
    # mask 0x2 -> channel 1 only; single channel device -> off
    assert hass.states.get("binary_sensor.kamera_motion").state == "off"
    with patch("custom_components.sofia_dvr.camera.async_get_image", return_value=b"RTSPFRAME") as m:
        img = await async_get_image(hass, "camera.kamera")
    assert img.content == b"RTSPFRAME"
    print("rtsp url:", m.call_args[0][1])
    assert m.call_args[0][1].startswith("rtsp://127.0.0.1:554/user=admin&password=&channel=1&stream=0.sdp")
    # options flow
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"rtsp_enabled": True, "rtsp_port": 8554, "camera_main_stream": True, "camera_sub_stream": False, "rtsp_url_template": "rtsp://{host}:{port}/ch{channel0}/{stream}"})
    await hass.async_block_till_done()
    from homeassistant.components.camera import async_get_stream_source
    print("stream:", await async_get_stream_source(hass, "camera.kamera"))
    assert await async_get_stream_source(hass, "camera.kamera") == "rtsp://127.0.0.1:8554/ch0/0"
    assert await hass.config_entries.async_unload(entry.entry_id)
    await d.stop()


async def test_sensor_options(hass: HomeAssistant, socket_enabled):
    d = FakeDVR(channels=2)
    await d.start()
    entry = MockConfigEntry(domain=DOMAIN, unique_id="abc123def", title="DVR",
        data={"host": "127.0.0.1", "port": d.port, "username": "admin", "password": "", "hash_type": "md5"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ent = lambda: sorted(e.entity_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id) if e.domain == "binary_sensor")
    print("default:", ent())
    assert ent() == ["binary_sensor.brama_motion", "binary_sensor.ogrod_motion"]
    assert entry.runtime_data.alarm_push is True

    # motion off, push off, polling off, recording + video loss on
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {
        "motion_enabled": False, "alarm_push": False, "motion_poll_interval": 0,
        "human_enabled": False, "video_loss_enabled": True, "recording_enabled": True})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    print("after:", ent())
    assert not any("motion" in e for e in ent())
    assert "binary_sensor.brama_recording" in ent() and "binary_sensor.ogrod_video_loss" in ent()
    c = entry.runtime_data
    assert c.alarm_push is False and c.motion_polling is False and c.update_interval.total_seconds() == 60
    ids = [m for m, b in d.received]
    last_login = len(ids) - 1 - ids[::-1].index(1000)
    assert 1500 not in ids[last_login:]  # no GUARD after reload
    assert hass.states.get("binary_sensor.brama_recording").state == "on"
    assert hass.states.get("binary_sensor.ogrod_video_loss").state == "off"

    # motion back on with push off -> polling every 10 s
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {
        "motion_enabled": True, "alarm_push": False, "motion_poll_interval": 10})
    await hass.async_block_till_done()
    c = entry.runtime_data
    assert c.motion_polling and c.update_interval.total_seconds() == 10
    assert hass.states.get("binary_sensor.ogrod_motion").state == "on"  # mask 0x2
    assert await hass.config_entries.async_unload(entry.entry_id)
    await d.stop()


async def test_camera_streams(hass: HomeAssistant, socket_enabled):
    d = FakeDVR(channels=2)
    await d.start()
    entry = MockConfigEntry(domain=DOMAIN, unique_id="abc123def", title="DVR",
        data={"host": "127.0.0.1", "port": d.port, "username": "admin", "password": "", "hash_type": "md5"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    cams = lambda: sorted(e.entity_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id) if e.domain == "camera")
    assert cams() == ["camera.brama", "camera.ogrod"]
    from homeassistant.components.camera import async_get_stream_source

    async def set_opts(**kw):
        r = await hass.config_entries.options.async_init(entry.entry_id)
        r = await hass.config_entries.options.async_configure(r["flow_id"], kw)
        await hass.async_block_till_done()
        return r

    r = await set_opts(camera_main_stream=False, camera_sub_stream=False)
    assert r["errors"] == {"base": "no_camera_stream"}

    await set_opts(camera_main_stream=True, camera_sub_stream=True)
    print("both:", cams())
    assert cams() == ["camera.brama", "camera.brama_sub", "camera.ogrod", "camera.ogrod_sub"]
    assert (await async_get_stream_source(hass, "camera.brama")).endswith("channel=1&stream=0.sdp?real_stream")
    assert (await async_get_stream_source(hass, "camera.ogrod_sub")).endswith("channel=2&stream=1.sdp?real_stream")

    await set_opts(camera_main_stream=False, camera_sub_stream=True)
    print("sub only:", cams())
    assert cams() == ["camera.brama_sub", "camera.ogrod_sub"]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await d.stop()


async def test_diagnostics(hass: HomeAssistant, socket_enabled):
    from custom_components.sofia_dvr.diagnostics import async_get_config_entry_diagnostics
    from custom_components.sofia_dvr.sofia import sofia_hash
    d = FakeDVR(channels=2, password_hash=sofia_hash("secret"))
    await d.start()
    entry = MockConfigEntry(domain=DOMAIN, unique_id="abc123def", title="DVR",
        data={"host": "127.0.0.1", "port": d.port, "username": "admin", "password": "secret", "hash_type": "md5"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    diag = await async_get_config_entry_diagnostics(hass, entry)
    txt = str(diag)
    assert "secret" not in txt and "abc123def" not in txt and "127.0.0.1" not in txt
    assert diag["device"]["config"]["Simplify.Encode"]["Ret"] == 100
    assert diag["device"]["config"]["NetWork.RemoteDeviceV3"]["Ret"] == 100
    assert "00:12:15:4a:7f:30" not in str(diag) and "192.168.88.200" not in str(diag) and "rtsp://u:p" not in str(diag)
    assert diag["device"]["log"]["types"] == {"Reboot": 2, "LogIn": 1, "SetTime": 1}
    assert "192.168.88.5" not in str(diag)
    assert not any(m in (1040, 1450, 1400) for m, b in d.received)  # read-only
    assert await hass.config_entries.async_unload(entry.entry_id)
    await d.stop()


async def test_ptz_switch(hass: HomeAssistant, socket_enabled):
    d = FakeDVR(channels=2)
    await d.start()
    entry = MockConfigEntry(domain=DOMAIN, unique_id="abc123def", title="DVR",
        data={"host": "127.0.0.1", "port": d.port, "username": "admin", "password": "", "hash_type": "md5"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    reg = er.async_get(hass)
    ptz = lambda: sorted(e.entity_id for e in er.async_entries_for_config_entry(reg, entry.entry_id)
                         if e.domain in ("button", "number") and "ptz" in e.unique_id)
    assert hass.states.get("switch.brama_ptz").state == "off"
    assert ptz() == []

    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.ogrod_ptz"}, blocking=True)
    await hass.async_block_till_done()
    print("PTZ entities:", ptz())
    assert hass.states.get("switch.ogrod_ptz").state == "on"
    assert "button.ogrod_ptz_up" in ptz() and "number.ogrod_ptz_speed" in ptz() and "button.ogrod_go_to_preset_2" in ptz()
    assert not any("brama" in e for e in ptz())

    await hass.services.async_call("number", "set_value", {"entity_id": "number.ogrod_ptz_speed", "value": 7}, blocking=True)
    await hass.services.async_call("number", "set_value", {"entity_id": "number.ogrod_ptz_move_time", "value": 0.2}, blocking=True)
    d.received.clear()
    await hass.services.async_call("button", "press", {"entity_id": "button.ogrod_ptz_up"}, blocking=True)
    await hass.services.async_call("button", "press", {"entity_id": "button.ogrod_go_to_preset_2"}, blocking=True)
    cmds = [(b["OPPTZControl"]["Command"], b["OPPTZControl"]["Parameter"]["Channel"], b["OPPTZControl"]["Parameter"]["Step"], b["OPPTZControl"]["Parameter"]["Preset"]) for m, b in d.received if m == 1400]
    print("PTZ cmds:", cmds)
    assert cmds == [("DirectionUp", 1, 7, 65535), ("DirectionUp", 1, 7, -1), ("GotoPreset", 1, 7, 2)]

    # options flow must keep PTZ channels
    r = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(r["flow_id"], {"motion_enabled": True})
    await hass.async_block_till_done()
    assert entry.options["ptz_channels"] == [1]
    assert hass.states.get("number.ogrod_ptz_speed").state == "7.0"  # restored after reload

    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.ogrod_ptz"}, blocking=True)
    await hass.async_block_till_done()
    assert ptz() == []
    assert await hass.config_entries.async_unload(entry.entry_id)
    await d.stop()
