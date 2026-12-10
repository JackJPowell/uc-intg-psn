"""Public-API regressions for common framework resource cleanup ordering.

:copyright: (c) 2026 by Jack Powell.
:license: MPL-2.0, see LICENSE for more details.
"""

import asyncio

import pytest
from ucapi_framework.device import (
    DeviceEvents,
    ExternalClientDevice,
    PersistentConnectionDevice,
    PollingDevice,
    StatelessHTTPDevice,
    WebSocketDevice,
    WebSocketPollingDevice,
)


class OwnedResources:
    """Model integration-owned resources closed by the common hook."""

    identifier = name = log_id = "reproducer"
    address = "192.0.2.1"

    def __init__(self):
        super().__init__(None)
        self.cleanup_started = asyncio.Event()
        self.finish_cleanup = asyncio.Event()
        self.ready = asyncio.Event()
        self.client_connected = False
        self.events.on(DeviceEvents.CONNECTED, lambda *_: self.ready.set())

    async def cleanup_resources(self):
        self.cleanup_started.set()
        await self.finish_cleanup.wait()

    async def verify_connection(self):
        pass

    async def establish_connection(self):
        return object()

    async def poll_device(self):
        pass

    async def create_websocket(self):
        return object()

    async def close_websocket(self):
        pass

    async def receive_message(self):
        await asyncio.Event().wait()

    async def handle_message(self, message):
        pass

    async def create_client(self):
        return object()

    async def connect_client(self):
        self.client_connected = True

    async def disconnect_client(self):
        self.client_connected = False

    def check_client_connected(self):
        return self.client_connected

    async def close_connection(self):
        pass

    async def maintain_connection(self):
        await asyncio.Event().wait()


@pytest.mark.parametrize(
    "base",
    [
        StatelessHTTPDevice,
        PollingDevice,
        WebSocketDevice,
        WebSocketPollingDevice,
        ExternalClientDevice,
        PersistentConnectionDevice,
    ],
    ids=lambda base: base.__name__,
)
async def test_reconnect_must_wait_for_integration_resource_cleanup(base):
    device = type("ResourceOwner", (OwnedResources, base), {})()
    assert await device.connect()
    await asyncio.wait_for(device.ready.wait(), 2)
    device.ready.clear()

    async def disconnect():
        if isinstance(device, WebSocketPollingDevice):
            await device.disconnect_all()
        else:
            await device.disconnect()

    reconnect_started = asyncio.Event()

    async def reconnect():
        reconnect_started.set()
        return await device.connect()

    disconnecting = asyncio.create_task(disconnect())
    connecting = None
    try:
        await asyncio.wait_for(device.cleanup_started.wait(), 2)
        connecting = asyncio.create_task(reconnect())
        await asyncio.wait_for(reconnect_started.wait(), 2)
        assert not connecting.done()
        assert not device.ready.is_set()
        device.finish_cleanup.set()
        await asyncio.wait_for(disconnecting, 2)
        assert await asyncio.wait_for(connecting, 2)
        # Worker-based connect(True) alone does not prove readiness.
        await asyncio.wait_for(device.ready.wait(), 2)
    finally:
        device.finish_cleanup.set()
        await disconnecting
        if connecting:
            await connecting
        await disconnect()
