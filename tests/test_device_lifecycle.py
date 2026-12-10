"""Device resource regressions at mocked transport boundaries.

:copyright: (c) 2026 by Jack Powell.
:license: MPL-2.0, see LICENSE for more details.
"""

import asyncio
import threading
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from ucapi_framework.device import DeviceEvents

from api import PlayStationNetwork
from const import PSNConfig
from psn import PSNAccount


async def test_cancelled_constructor_is_retained_and_closed(monkeypatch):
    device = PSNAccount(PSNConfig("account", "PSN", "secret"))
    loop = asyncio.get_running_loop()
    started, release = asyncio.Event(), threading.Event()
    client = SimpleNamespace(close=Mock())
    connected = Mock()
    device.events.on(DeviceEvents.CONNECTED, connected)

    def construct(*_args):
        loop.call_soon_threadsafe(started.set)
        assert release.wait(5)
        return client

    monkeypatch.setattr("psn.PlayStationNetwork", construct)
    connection = asyncio.create_task(device.connect())
    try:
        await asyncio.wait_for(started.wait(), 2)
        connection.cancel()
    finally:
        release.set()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(connection, 2)
    connected.assert_not_called()
    client.close.assert_called_once()
    assert device._psn is device._executor is None
    assert not device.is_connected
    monkeypatch.setattr("psn.PlayStationNetwork", lambda *_: client)
    device.poll_device = AsyncMock()
    assert await device.connect()
    await device.disconnect()
    assert client.close.call_count == 2


async def test_failed_startup_closes_controller_and_executor(monkeypatch):
    cfg = PSNConfig("account", "PSN", "secret", ps_device={"device_ip": "192.0.2.1", "rp_key": "key"})
    device = PSNAccount(cfg)
    control = SimpleNamespace(close=AsyncMock())
    monkeypatch.setattr("psn.ConsoleController", lambda *args, **kwargs: control)
    monkeypatch.setattr("psn.PlayStationNetwork", Mock(side_effect=ValueError("construction failed")))
    errors, connected = Mock(), Mock()
    device.events.on(DeviceEvents.ERROR, errors)
    device.events.on(DeviceEvents.CONNECTED, connected)
    assert not await device.connect()
    errors.assert_called_once()
    connected.assert_not_called()
    control.close.assert_awaited_once()
    assert device._control is device._executor is None


async def test_controller_close_failure_does_not_skip_cloud_cleanup(monkeypatch, caplog):
    device = PSNAccount(PSNConfig("account", "PSN", "secret"))
    client = SimpleNamespace(close=Mock())
    monkeypatch.setattr("psn.PlayStationNetwork", lambda *_: client)
    device.poll_device = AsyncMock()
    assert await device.connect()
    executor = device._executor
    device._control = SimpleNamespace(close=AsyncMock(side_effect=OSError("controller close failed")))
    await device.disconnect()
    assert "controller close failed" in caplog.text
    client.close.assert_called_once()
    assert device._control is device._psn is device._executor is None
    assert not device.is_connected
    with pytest.raises(RuntimeError, match="shutdown"):
        executor.submit(lambda: None)
    await device.disconnect()
    assert await device.connect()
    await device.disconnect()


async def test_cleanup_drains_cancelled_thread_request_before_closing(monkeypatch):
    device = PSNAccount(PSNConfig("account", "PSN", "secret"))
    loop = asyncio.get_running_loop()
    started, closing, release = asyncio.Event(), asyncio.Event(), threading.Event()
    order = []
    client = SimpleNamespace(close=lambda: order.append("closed"))
    monkeypatch.setattr("psn.PlayStationNetwork", lambda *_: client)
    device.poll_device = AsyncMock()
    assert await device.connect()

    def request():
        loop.call_soon_threadsafe(started.set)
        assert release.wait(5)
        order.append("request finished")

    device._control = SimpleNamespace(close=AsyncMock(side_effect=closing.set))
    request_task = asyncio.create_task(device._call(request))
    cleanup = None
    try:
        await asyncio.wait_for(started.wait(), 2)
        request_task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await request_task
        cleanup = asyncio.create_task(device.disconnect())
        await asyncio.wait_for(closing.wait(), 2)
        assert order == []
    finally:
        release.set()
        if cleanup:
            await asyncio.wait_for(cleanup, 2)
        else:
            await device.disconnect()
    assert order == ["request finished", "closed"]


async def test_releasing_controls_keeps_account_polling():
    device = PSNAccount(PSNConfig("local", "Local"))
    device.poll_device = AsyncMock()
    assert await device.connect()
    device._control = SimpleNamespace(release_session=AsyncMock(), close=AsyncMock())
    try:
        await device.release_session()
        device._control.release_session.assert_awaited_once_with(pause_seconds=120)
        assert device.is_connected
        device._control.close.assert_not_awaited()
    finally:
        await device.disconnect()


def test_client_initialization_failure_closes_allocated_session(monkeypatch):
    session = SimpleNamespace(mount=Mock(), close=Mock())
    limiter = SimpleNamespace(close=Mock())
    upstream = SimpleNamespace(
        authenticator=SimpleNamespace(request_builder=SimpleNamespace(session=session, limiter=limiter)),
        me=Mock(side_effect=ValueError("invalid client")),
    )
    monkeypatch.setattr("api.PSNAWP", lambda *args, **kwargs: upstream)
    with pytest.raises(ValueError, match="invalid client"):
        PlayStationNetwork("token", Mock())
    session.close.assert_called_once()
    limiter.close.assert_called_once()


@pytest.mark.parametrize("session_failure", [False, True])
def test_client_close_also_stops_limiter(session_failure):
    session = SimpleNamespace(close=Mock(side_effect=OSError("close failed") if session_failure else None))
    limiter = SimpleNamespace(close=Mock())
    client = object.__new__(PlayStationNetwork)
    client.psn = SimpleNamespace(
        authenticator=SimpleNamespace(request_builder=SimpleNamespace(session=session, limiter=limiter))
    )
    client.close()
    session.close.assert_called_once()
    limiter.close.assert_called_once()


async def test_entrypoint_cancellation_shuts_down_devices_before_shared_limiter(monkeypatch):
    import driver as driver_module

    initialized = asyncio.Event()
    order = []

    async def run():
        await asyncio.Event().wait()

    driver = SimpleNamespace(
        api=SimpleNamespace(config_dir_path="/tmp", init=AsyncMock(side_effect=lambda *_args: initialized.set())),
        register_all_device_instances=AsyncMock(),
        run=AsyncMock(side_effect=run),
        shutdown=AsyncMock(side_effect=lambda: order.append("devices stopped")),
        on_device_added=Mock(),
        on_device_removed=Mock(),
    )
    monkeypatch.setattr(driver_module, "PSNIntegrationDriver", lambda **kwargs: driver)
    monkeypatch.setattr(driver_module, "BaseConfigManager", lambda *args, **kwargs: Mock())
    monkeypatch.setattr(driver_module.PSNSetupFlow, "create_handler", lambda _: Mock())
    monkeypatch.setattr(driver_module, "close_request_limiter", lambda: order.append("shared limiter closed"))
    task = asyncio.create_task(driver_module.main())
    await asyncio.wait_for(initialized.wait(), 2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, 2)
    driver.shutdown.assert_awaited_once()
    assert order == ["devices stopped", "shared limiter closed"]


async def test_cancelled_disconnect_keeps_cleanup_alive_and_blocks_reconnect(monkeypatch):
    device = PSNAccount(PSNConfig("account", "PSN", "secret"))
    clients = [SimpleNamespace(close=Mock()), SimpleNamespace(close=Mock())]
    constructor = Mock(side_effect=clients)
    monkeypatch.setattr("psn.PlayStationNetwork", constructor)
    device.poll_device = AsyncMock()
    assert await device.connect()
    closing, release, reconnect_started = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def close_controller():
        closing.set()
        await release.wait()

    async def reconnect():
        reconnect_started.set()
        return await device.connect()

    controller = SimpleNamespace(close=AsyncMock(side_effect=close_controller))
    device._control = controller
    disconnecting = asyncio.create_task(device.disconnect())
    connecting = None
    try:
        await asyncio.wait_for(closing.wait(), 2)
        disconnecting.cancel()
        with pytest.raises(asyncio.CancelledError):
            await disconnecting
        connecting = asyncio.create_task(reconnect())
        await asyncio.wait_for(reconnect_started.wait(), 2)
        assert not connecting.done()
        assert constructor.call_count == 1
        clients[0].close.assert_not_called()
        release.set()
        assert await asyncio.wait_for(connecting, 2)
        clients[0].close.assert_called_once()
        assert constructor.call_count == 2
        assert device.is_connected
    finally:
        release.set()
        if connecting:
            await connecting
        await device.disconnect()
    controller.close.assert_awaited_once()
    clients[1].close.assert_called_once()


async def test_cleanup_stops_refresh_workers_before_closing_transports():
    device = PSNAccount(PSNConfig("local", "Local"))
    device.poll_device = AsyncMock()
    started, stopped = asyncio.Event(), asyncio.Event()

    async def refresh():
        try:
            started.set()
            await asyncio.Event().wait()
        finally:
            stopped.set()

    async def close_controller():
        assert stopped.is_set()

    assert await device.connect()
    device._control = SimpleNamespace(close=AsyncMock(side_effect=close_controller))
    device._schedule("refresh", refresh)
    await asyncio.wait_for(started.wait(), 2)
    await device.shutdown()
    assert stopped.is_set()
    assert not device._background_tasks
    assert device._control is None
    assert not device.is_connected
