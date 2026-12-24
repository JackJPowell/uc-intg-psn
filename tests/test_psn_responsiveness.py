"""Offline regressions for reconnect authentication and shared history requests."""

import asyncio
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from psnawp_api.core.psnawp_exceptions import PSNAWPUnauthorizedError
from requests import ConnectionError, Request, Response, Timeout

from api import PlayStationNetwork, PlayStationNetworkData, TimeoutAdapter
from const import PSNConfig
from psn import PSNAccount


@pytest.mark.parametrize("failed", [False, True])
def test_http_timing_excludes_credentials_even_when_request_fails(monkeypatch, caplog, failed):
    request = Request(
        "GET",
        "https://example.invalid/oauth?code=secret-code",
        headers={"Cookie": "npsso=secret-cookie"},
    ).prepare()
    response = Response()
    response.status_code = 200
    transport = Mock(
        side_effect=Timeout("secret-error") if failed else None,
        return_value=response,
    )
    monkeypatch.setattr("api.HTTPAdapter.send", transport)
    monkeypatch.setattr("api._PSN_REQUEST_LIMITER", Mock())
    with caplog.at_level("DEBUG", logger="api"):
        if failed:
            with pytest.raises(Timeout):
                TimeoutAdapter().send(request)
        else:
            assert TimeoutAdapter().send(request) is response
    assert "PSN HTTP GET example.invalid/oauth finished in" in caplog.text
    assert f"status={'failed' if failed else '200'}" in caplog.text
    assert "secret" not in caplog.text
    assert transport.call_args.kwargs["timeout"] == (3, 10)


@pytest.mark.parametrize("reuse_token", [False, True])
def test_login_request_chain_and_presence_without_device_discovery(monkeypatch, reuse_token):
    token = {
        "access_token": "access",
        "access_token_expires_at": time.time() + 3600,
        "expires_in": 3600,
        "refresh_token": "refresh",
        "refresh_token_expires_in": 86400,
    }
    responses = []
    if not reuse_token:
        authorization = Response()
        authorization.status_code = 302
        authorization.headers["Location"] = "com.scee.psxandroid.scecompcall://redirect?code=example"
        responses.append(authorization)
        access = Response()
        access.status_code = 200
        access._content = json.dumps(token).encode()
        responses.append(access)
    profile = Response()
    profile.status_code = 200
    profile._content = b'{"profile":{"accountId":"123","onlineId":"Player"}}'
    presence = Response()
    presence.status_code = 200
    presence._content = b'{"basicPresence":{"primaryPlatformInfo":{"onlineStatus":"online"}}}'
    responses.extend([profile, presence])

    def send(request, **kwargs):
        response = responses.pop(0)
        response.request = request
        response.url = request.url
        return response

    transport = Mock(side_effect=send)
    monkeypatch.setattr("api.HTTPAdapter.send", transport)
    api = PlayStationNetwork("unused", None, token_response=token if reuse_token else None)
    try:
        assert transport.call_count == 0  # Construction does not authenticate.
        assert api.get_user().account_id == "123"
        assert transport.call_count == (1 if reuse_token else 3)
        assert api.get_data().account_id == "123"
        assert transport.call_count == (2 if reuse_token else 4)
        assert "/basicPresences" in transport.call_args.args[0].url
    finally:
        api.close()


@pytest.mark.parametrize("changed_token,authenticated", [(False, True), (True, True), (False, False)])
async def test_reconnect_reuses_only_verified_credentials_for_same_npsso(monkeypatch, changed_token, authenticated):
    token = {"access_token": "access", "access_token_expires_at": 123, "refresh_token": "refresh"}
    upstreams = []

    def create_upstream(*args, **kwargs):
        upstream = SimpleNamespace(
            authenticator=SimpleNamespace(
                token_response=kwargs["token_response"],
                request_builder=SimpleNamespace(session=Mock(), limiter=Mock()),
            ),
            me=Mock(),
        )
        upstreams.append(upstream)
        return upstream

    monkeypatch.setattr("api.PSNAWP", create_upstream)
    device = PSNAccount(PSNConfig("account", "PSN", "original"))
    device.poll_device = AsyncMock()
    try:
        assert await device.connect()
        upstreams[0].authenticator.token_response = token
        device.psn_authenticated = authenticated
        await device.disconnect()
        if changed_token:
            device._device_config.npsso = "replacement"
        assert await device.connect()
        restored = upstreams[1].authenticator.token_response
        if authenticated and not changed_token:
            assert restored == token
            assert restored is not token
        else:
            assert restored is None
        # Reusing credentials still requires a fresh account identity check.
        assert device.psn_authenticated is None
    finally:
        await device.disconnect()


async def test_history_scan_releases_session_worker_between_pages():
    device = PSNAccount(PSNConfig("account", "PSN", "secret"))
    device._executor = ThreadPoolExecutor(max_workers=1)
    loop = asyncio.get_running_loop()
    started, release = asyncio.Event(), threading.Event()
    order = []
    target = SimpleNamespace(title_id="PPSA12345_00")

    def page(limit, offset):
        order.append(offset)
        if offset == 0:
            loop.call_soon_threadsafe(started.set)
            assert release.wait(5)
            assert limit == 20
            return [SimpleNamespace(title_id="PPSA54321")] * 20, 21
        return [target], 21

    device._psn = SimpleNamespace(get_cached_game_details=Mock(return_value=None), get_game_page=page, close=Mock())
    scan = asyncio.create_task(device.get_game_details("PPSA12345"))
    browse = None
    try:
        await asyncio.wait_for(started.wait(), 2)
        browse = asyncio.create_task(device._call(lambda: order.append("browse")))
        await asyncio.sleep(0)
        release.set()
        assert await asyncio.wait_for(scan, 2) is target
        await browse
        assert order == [0, "browse", 20]
    finally:
        release.set()
        await asyncio.gather(scan, *([browse] if browse else []), return_exceptions=True)
        await device.cleanup_resources()


async def test_history_details_reuses_browser_cache_without_fetching_pages():
    device = PSNAccount(PSNConfig("account", "PSN", "secret"))
    api = object.__new__(PlayStationNetwork)
    target = SimpleNamespace(title_id="PPSA12345")
    api._titles = {target.title_id: target}
    api._title_expiry = {target.title_id: float("inf")}
    api.get_game_page = Mock(side_effect=AssertionError("Cached history needs no request"))
    device._psn = api

    async def call(function, *args):
        return function(*args)

    device._call = call
    assert await device.get_game_details("PPSA12345_00") is target
    api.get_game_page.assert_not_called()


async def test_cold_history_lookup_stops_after_small_recent_page():
    device = PSNAccount(PSNConfig("account", "PSN", "secret"))
    target = SimpleNamespace(title_id="PPSA12345_00")
    api = SimpleNamespace(
        get_cached_game_details=Mock(return_value=None), get_game_page=Mock(return_value=([target], 1000))
    )
    device._psn = api

    async def call(function, *args):
        return function(*args)

    device._call = call
    assert await device.get_game_details("PPSA12345") is target
    api.get_game_page.assert_called_once_with(20, 0)


def test_inventory_artwork_uses_cached_history_and_batches_missing_titles():
    api = object.__new__(PlayStationNetwork)
    api._metadata = {}
    api._titles = {"PPSA12345": SimpleNamespace(name="Cached game", image_url="cached.png")}
    api.get_game_page = Mock(side_effect=AssertionError("Artwork must not scan account history"))
    api.client = SimpleNamespace(
        trophy_titles_for_title=Mock(
            return_value=[
                SimpleNamespace(np_title_id="PPSA54321_00", title_name="Other game", title_icon_url="other.png")
            ]
        )
    )
    assert api.get_title_metadata(["PPSA12345", "PPSA54321"]) == {
        "PPSA12345": {"name": "Cached game", "image": "cached.png"},
        "PPSA54321": {"name": "Other game", "image": "other.png"},
    }
    api.client.trophy_titles_for_title.assert_called_once_with(["PPSA54321_00"])
    api.get_game_page.assert_not_called()


@pytest.mark.parametrize("authenticated", [None, False, True])
async def test_active_game_metrics_are_queued_before_account_totals_and_inventory(authenticated):
    device = PSNAccount(PSNConfig("account", "PSN", "secret", launch_device_id="console"))
    device._psn = Mock()
    device.psn_authenticated = authenticated
    device.psn_media_title_id = "PPSA12345"
    device._schedule = Mock()
    device._schedule_account_refreshes()
    assert [call.args[0] for call in device._schedule.call_args_list] == [
        "progress",
        "game_statistics",
        "trophies",
        "inventory",
    ]


@pytest.mark.parametrize("authenticated", [None, False, True])
@pytest.mark.parametrize("rejected", [False, True])
async def test_library_requests_reach_psn_regardless_of_authentication_sensor(authenticated, rejected):
    device = PSNAccount(PSNConfig("account", "PSN", "secret"))
    device._psn = SimpleNamespace(get_game_page=Mock())
    device.psn_authenticated = authenticated
    device._call = AsyncMock(return_value=([], 0))
    if rejected:
        device._call.side_effect = PSNAWPUnauthorizedError("Expired token")
        with pytest.raises(PSNAWPUnauthorizedError):
            await device.get_game_library(20, 0)
    else:
        assert await device.get_game_library(20, 0) == ([], 0)
    device._call.assert_awaited_once_with(device._psn.get_game_page, 20, 0)


@pytest.mark.parametrize("authenticated", [None, False, True])
async def test_launch_requests_reach_psn_regardless_of_authentication_sensor(monkeypatch, authenticated):
    device = PSNAccount(PSNConfig("account", "PSN", "secret", launch_device_id="console"))
    device._psn = Mock()
    device.psn_authenticated = authenticated
    device._call = AsyncMock()
    service = SimpleNamespace(launch=Mock())
    monkeypatch.setattr("psn.SonyConsoleService", lambda _: service)
    await device.launch_game("PPSA12345")
    device._call.assert_awaited_once_with(service.launch, "PPSA12345", "console")


@pytest.mark.parametrize("stage", ["get_user", "get_data"])
@pytest.mark.parametrize("failure", [ConnectionError, Timeout])
async def test_initial_presence_retries_transport_failures(monkeypatch, stage, failure):
    device = PSNAccount(PSNConfig("account", "PSN", "secret", psn_account_id="123"))
    data = PlayStationNetworkData({}, "Player", "123", False, {}, {}, [])
    client = SimpleNamespace(
        get_user=Mock(return_value=SimpleNamespace(account_id="123")), get_data=Mock(return_value=data)
    )
    getattr(client, stage).side_effect = [failure(), failure(), getattr(client, stage).return_value]
    device._psn = client
    device._call = AsyncMock(side_effect=lambda fn, *args: fn(*args))
    device._publish = Mock()
    device._schedule_account_refreshes = Mock()
    device.push_update = Mock()
    sleep = AsyncMock()
    monkeypatch.setattr("psn.asyncio.sleep", sleep)

    await device._refresh_presence()

    assert [call.args for call in sleep.await_args_list] == [(2,), (5,)]
    assert getattr(client, stage).call_count == 3
    assert device.psn_authenticated is True
    assert device.psn_error == ""
    assert device._presence_data is data


@pytest.mark.parametrize(
    "authenticated, failure, attempts",
    [
        (None, ConnectionError, 3),
        (True, ConnectionError, 1),
        (None, PSNAWPUnauthorizedError, 1),
        (None, ValueError, 1),
    ],
)
async def test_presence_retry_is_bounded_and_only_for_initial_transport_errors(
    monkeypatch, authenticated, failure, attempts
):
    device = PSNAccount(PSNConfig("account", "PSN", "secret"))
    device._psn = Mock()
    device.psn_authenticated = authenticated
    device._call = AsyncMock(side_effect=failure("unavailable"))
    device._publish = Mock()
    device._schedule_account_refreshes = Mock()
    sleep = AsyncMock()
    monkeypatch.setattr("psn.asyncio.sleep", sleep)

    await device._refresh_presence()

    assert device._call.await_count == attempts
    assert sleep.await_count == attempts - 1
    assert device.psn_authenticated is (False if failure is PSNAWPUnauthorizedError else authenticated)
    device._publish.assert_called_once()
    device._schedule_account_refreshes.assert_called_once()


async def test_disconnect_cancels_initial_presence_retry_without_blocking_other_work(monkeypatch):
    device = PSNAccount(PSNConfig("account", "PSN", "secret"))
    device._psn = Mock()
    retry_started, release = asyncio.Event(), asyncio.Event()
    real_sleep = asyncio.sleep

    async def retry_sleep(delay):
        retry_started.set()
        await release.wait()

    monkeypatch.setattr("psn.asyncio.sleep", retry_sleep)
    device._call = AsyncMock(side_effect=ConnectionError("not ready"))
    device._schedule("presence", device._refresh_presence)
    task = device._background_tasks["presence"]
    await asyncio.wait_for(retry_started.wait(), timeout=1)
    other_work = AsyncMock()
    device._schedule("other_sensor", other_work)
    await real_sleep(0)
    other_work.assert_awaited_once()

    await device.cleanup_resources()

    assert task.cancelled()
    assert device._background_tasks == {}
    assert device._call.await_count == 1
