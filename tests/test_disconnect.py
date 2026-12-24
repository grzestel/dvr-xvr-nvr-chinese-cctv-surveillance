"""Connection dropped while a request waits for the lock (recorder reboot)."""
import asyncio
import pytest
from custom_components.sofia_dvr.sofia import SofiaClient, SofiaConnectionError
from .fake_dvr import FakeDVR


async def test_drop_while_waiting_for_lock(socket_enabled):
    d = FakeDVR(channels=1)
    await d.start()
    c = SofiaClient("127.0.0.1", d.port, "admin", "")
    await c.connect()
    await c._lock.acquire()          # another request is in flight
    waiter = asyncio.ensure_future(c.get_system_info())
    await asyncio.sleep(0.05)
    for w in list(d.writers):        # recorder reboots: connection drops
        w.close()
    await asyncio.sleep(0.2)
    c._lock.release()
    with pytest.raises(SofiaConnectionError):
        await waiter
    await c.close()
    await d.stop()
