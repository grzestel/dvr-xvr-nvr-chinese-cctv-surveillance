"""Fake Sofia DVR for tests."""
import asyncio, json, struct, sys
sys.path.insert(0, "/home/claude/out/custom_components/sofia_dvr")
HEADER = struct.Struct("<BBBBIIBBHI")
JPEG = b"\xff\xd8\xff\xe0" + b"FAKEJPEG" * 10 + b"\xff\xd9"

class FakeDVR:
    def __init__(self, password_hash="tlJwpbo6", channels=4, snap=True, guard=True):
        self.password_hash = password_hash; self.channels = channels
        self.snap = snap; self.guard = guard
        self.received = []; self.writers = []
    async def start(self):
        self.server = await asyncio.start_server(self.handle, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]
        return self.port
    async def stop(self):
        for w in self.writers: w.close()
        self.server.close()
    def pkt(self, msgid, body, sid=0x1234):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode() + b"\n\x00"
        return HEADER.pack(0xff, 1, 0, 0, sid, 0, 0, 0, msgid, len(raw)) + raw
    async def push_alarm(self, channel, event, status):
        for w in list(self.writers):
            if w.is_closing(): continue
            try:
              w.write(self.pkt(1504, {"Name": "AlarmInfo", "AlarmInfo": {"Channel": channel, "Event": event, "Status": status, "StartTime": "2026-12-22 19:00:00"}, "SessionID": "0x00001234"}))
              await w.drain()
            except ConnectionError:
              pass
    async def handle(self, r, w):
        self.writers.append(w)
        try:
            while True:
                h = await r.readexactly(20)
                *_, msgid, size = HEADER.unpack(h)
                body = json.loads((await r.readexactly(size)).decode()) if size else {}
                self.received.append((msgid, body))
                name = body.get("Name")
                if msgid == 1000:
                    ok = body["PassWord"] == self.password_hash
                    rep = {"Ret": 100 if ok else 203, "SessionID": "0x00001234", "AliveInterval": 21, "ChannelNum": self.channels, "DeviceType ": "HVR"}
                    w.write(self.pkt(1001, rep, sid=0x1234 if ok else 0))
                elif msgid == 1020 and name == "SystemInfo":
                    w.write(self.pkt(1021, {"Ret": 100, "Name": "SystemInfo", "SystemInfo": {"SerialNo": "abc123def", "HardWare": "MBD6304T", "SoftWareVersion": "V4.02.R11.34500140.12001.131600.00000", "DeviceRunTime": "0x00000E10", "VideoInChannel": self.channels, "DigChannel": 0}}))
                elif msgid == 1020 and name == "StorageInfo":
                    w.write(self.pkt(1021, {"Ret": 100, "Name": "StorageInfo", "StorageInfo": [{"PlysicalNo": 0, "PartNumber": 1, "Partition": [{"TotalSpace": "0x000E8E00", "RemainSpace": "0x00038E00", "Status": 0}]}]}))
                elif msgid == 1020 and name == "WorkState":
                    w.write(self.pkt(1021, {"Ret": 100, "Name": "WorkState", "WorkState": {"AlarmState": {"VideoMotion": "0x00000002", "VideoLoss": "0x00000008", "AlarmIn": 0}, "ChannelState": [{"Record": True, "Bitrate": 512}] * self.channels}}))
                elif msgid == 1042 and name == "Simplify.Encode":
                    fmt = lambda res, fps, br: {"AudioEnable": False, "VideoEnable": True, "Video": {"BitRate": br, "BitRateControl": "VBR", "Compression": "H.265", "FPS": fps, "GOP": 2, "Quality": 4, "Resolution": res}}
                    w.write(self.pkt(1043, {"Ret": 100, "Name": "Simplify.Encode", "Simplify.Encode": [{"MainFormat": fmt("1080P", 25, 2048), "ExtraFormat": fmt("D1", 10, 512)}] * self.channels}))
                elif msgid == 1042 and name == "NetWork.RemoteDeviceV3":
                    w.write(self.pkt(1043, {"Ret": 100, "Name": name, name: [{"Decoder": [{"MacAddr": "00:12:15:4a:7f:30", "IPAddress": "192.168.88.200", "PassWord": "x", "MainRtspUrl": "rtsp://u:p@cam/1"}]}]}))
                elif msgid == 1442:
                    pos = body["OPLogQuery"]["LogPosition"]
                    log = [
                        {"Position": 0, "Time": "2026-11-03 07:12:40", "Type": "Reboot", "User": "System", "Data": ""},
                        {"Position": 1, "Time": "2026-12-01 10:00:00", "Type": "LogIn", "User": "admin", "Data": "192.168.88.5"},
                        {"Position": 2, "Time": "2026-12-20 18:30:05", "Type": "Reboot", "User": "System", "Data": ""},
                        {"Position": 3, "Time": "2026-12-21 08:00:00", "Type": "SetTime", "User": "admin", "Data": ""},
                    ]
                    page = log[pos:pos + 2]
                    w.write(self.pkt(1443, {"Ret": 100, "Name": "OPLogQuery", "OPLogQuery": page or None}))
                elif msgid == 1048:
                    w.write(self.pkt(1049, {"Ret": 100, "Name": "ChannelTitle", "ChannelTitle": ["Brama", "Ogród", "", "Garaż"][: self.channels]}))
                elif msgid == 1500:
                    w.write(self.pkt(1501, {"Ret": 100 if self.guard else 103, "Name": ""}))
                elif msgid == 1560:
                    w.write(self.pkt(1561, JPEG if self.snap else {"Ret": 605}))
                elif msgid == 1006:
                    w.write(self.pkt(1007, {"Ret": 100, "Name": "KeepAlive"}))
                elif msgid in (1400, 1450, 1590):
                    w.write(self.pkt(msgid + 1, {"Ret": 100, "Name": name}))
                else:
                    w.write(self.pkt(msgid + 1, {"Ret": 103}))
                await w.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            self.writers.remove(w); w.close()
