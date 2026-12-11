"""The shipped test doubles drive a real client end to end, with no network."""

from __future__ import annotations

import asyncio
import subprocess
import sys
from collections.abc import AsyncIterator, Callable

import pytest

from anker_eufy_security._logging import redact_serial
from anker_eufy_security.client import EufySecurity
from anker_eufy_security.cloud import const
from anker_eufy_security.cloud.status import LoginNeed
from anker_eufy_security.devices.recipes import SubCommand
from anker_eufy_security.events import Event, SecurityEvent
from anker_eufy_security.exceptions import (
    CloudApiError,
    CommunicationError,
    LoginChallengeError,
    LoginLimitedError,
    ProtocolError,
    RateLimitedError,
    SessionRejectedError,
    SessionReplacedError,
    StationUnreachableError,
)
from anker_eufy_security.install import InstallState
from anker_eufy_security.p2p import session as session_module
from anker_eufy_security.p2p.messages import RECEIPT_NOT_HANDLED, device_msg
from anker_eufy_security.p2p.pppp import MsgType, decode_packet, encode_packet
from anker_eufy_security.p2p.session import P2PCredentials, StationSession
from anker_eufy_security.p2p.xzyh import FrameType
from anker_eufy_security.storage import MemoryStore
from anker_eufy_security.testing import (
    SYNTHETIC,
    FakeCloud,
    FakeStation,
    build_eufy_security,
    camera_device,
    station_device,
    warm_store,
)


@pytest.fixture
async def fake() -> AsyncIterator[FakeStation]:
    station = FakeStation()
    await station.start()
    yield station
    station.stop()


def client_for(
    fake: FakeStation, cloud: FakeCloud, store: MemoryStore | None = None
) -> EufySecurity:
    return build_eufy_security(
        email=SYNTHETIC.email,
        store=store if store is not None else warm_store(email=SYNTHETIC.email, cloud=cloud),
        cloud=cloud,
        stations={fake.serial: fake},
    )


async def wait_until(predicate: Callable[[], bool]) -> None:
    async with asyncio.timeout(5):
        while not predicate():
            await asyncio.sleep(0.02)


async def test_a_warm_restart_makes_only_the_model_scan_request(fake: FakeStation) -> None:
    cloud = FakeCloud.for_stations(fake)
    eufy = client_for(fake, cloud)
    try:
        await eufy.async_login()
        stations = await eufy.async_discover()
        errors = await eufy.async_start(push=False)
    finally:
        await eufy.async_close()
    assert errors == {}
    assert [s.serial for s in stations] == [fake.serial]
    assert [d.device_sn for d in stations[0].sub_devices] == [SYNTHETIC.camera_sn]
    assert fake.conn_inits == 1  # the cached key handshook
    assert cloud.calls == ["things"]  # no login, no device list, no key


async def test_a_cold_start_records_each_cloud_request_redacted(fake: FakeStation) -> None:
    cloud = FakeCloud.for_stations(fake)
    eufy = client_for(fake, cloud, MemoryStore())
    try:
        await eufy.async_login()
        await eufy.async_discover()
        assert await eufy.async_start(push=False) == {}
    finally:
        await eufy.async_close()
    # Calls to other regions (``call@region``) are left to the region tests.
    home_region_calls = [call for call in cloud.calls if "@" not in call]
    assert home_region_calls == [
        "login",
        "devices",
        "houses",
        "things",
        "cipher:T8030***2345",
    ]


async def test_a_region_lists_its_own_devices(fake: FakeStation) -> None:
    cloud = FakeCloud.for_stations(fake, region="us")
    eufy = client_for(fake, cloud, MemoryStore())
    try:
        await eufy.async_login()
        stations = await eufy.async_discover()
    finally:
        await eufy.async_close()
    assert {station.device.region for station in stations} == {"us"}
    assert cloud.calls[:6] == [
        "login@eu",
        "login",
        "devices@eu",
        "houses@eu",
        "devices",
        "houses",
    ]


async def test_a_login_error_is_raised_and_the_cloud_status_agrees(fake: FakeStation) -> None:
    """A throttle code holds off as the cloud's answer with that code does."""
    error = LoginLimitedError(retry_after=60, code=const.CloudCode.MAX_LOGIN_LIMIT)
    cloud = FakeCloud.for_stations(fake, login_error=error)
    eufy = client_for(fake, cloud, MemoryStore())
    try:
        with pytest.raises(LoginLimitedError) as raised:
            await eufy.async_login()
        status = await eufy.async_cloud_status()
        with pytest.raises(LoginLimitedError):
            await eufy.async_login()  # refused locally: no second login reaches the cloud
    finally:
        await eufy.async_close()
    assert raised.value.code == const.CloudCode.MAX_LOGIN_LIMIT
    assert status.login_need is LoginNeed.CACHED_PASSWORD
    assert status.login_hold_off == pytest.approx(const.LOGIN_HOLD_OFF_SECONDS, abs=5)
    assert status.next_login_allowed_in > 0
    assert cloud.calls == ["login"]


async def test_a_login_error_without_a_throttle_code_holds_off_for_its_retry_after() -> None:
    cloud = FakeCloud(login_error=LoginLimitedError(retry_after=60))
    eufy = build_eufy_security(email=SYNTHETIC.email, store=MemoryStore(), cloud=cloud)
    try:
        with pytest.raises(LoginLimitedError) as raised:
            await eufy.async_login()
        status = await eufy.async_cloud_status()
    finally:
        await eufy.async_close()
    assert raised.value is cloud.login_error
    assert status.login_hold_off is not None
    assert 0 < status.login_hold_off <= 60


async def _captcha_challenge(
    eufy: EufySecurity, *, captcha_id: str | None = None, captcha_answer: str | None = None
) -> LoginChallengeError:
    with pytest.raises(LoginChallengeError) as raised:
        await eufy.async_login(captcha_id=captcha_id, captcha_answer=captcha_answer)
    return raised.value


async def test_a_captcha_login_succeeds_with_the_latest_captchas_answer() -> None:
    """eufy's "needs a captcha" (100032), then the answer; solved, none is asked again."""
    cloud = FakeCloud(captcha_answer="WXYZ")
    eufy = build_eufy_security(email=SYNTHETIC.email, store=MemoryStore(), cloud=cloud)
    try:
        first = await _captcha_challenge(eufy)
        await eufy.async_login(captcha_id=first.captcha_id, captcha_answer="WXYZ")
        await eufy.async_login(force=True)
    finally:
        await eufy.async_close()
    assert first.kind == "captcha"
    assert first.code == const.CloudCode.LOGIN_NEED_CAPTCHA
    assert first.captcha_id == "captcha-1"
    assert first.captcha_image == f"data:image/png;base64,{cloud.captcha_image}"
    assert cloud.captcha_answers == [("captcha-1", "WXYZ")]
    assert cloud.captcha_solved
    assert [c for c in cloud.calls if "@" not in c] == ["login", "captcha", "login", "login"]


async def test_a_wrong_or_stale_captcha_answer_gets_a_new_captcha() -> None:
    """A wrong answer, and the right answer to an older captcha, get "wrong captcha"."""
    cloud = FakeCloud(captcha_answer="WXYZ")
    eufy = build_eufy_security(email=SYNTHETIC.email, store=MemoryStore(), cloud=cloud)
    try:
        first = await _captcha_challenge(eufy)
        wrong = await _captcha_challenge(eufy, captcha_id=first.captcha_id, captcha_answer="ABCD")
        stale = await _captcha_challenge(eufy, captcha_id=first.captcha_id, captcha_answer="WXYZ")
    finally:
        await eufy.async_close()
    assert wrong.code == stale.code == const.CloudCode.LOGIN_CAPTCHA_ERROR
    assert [first.captcha_id, wrong.captcha_id, stale.captcha_id] == [
        "captcha-1",
        "captcha-2",
        "captcha-3",
    ]
    assert cloud.captcha_answers == [("captcha-1", "ABCD"), ("captcha-1", "WXYZ")]
    assert not cloud.captcha_solved


async def test_a_login_error_is_met_before_the_captcha() -> None:
    cloud = FakeCloud(captcha_answer="WXYZ", login_error=LoginLimitedError(retry_after=60))
    eufy = build_eufy_security(email=SYNTHETIC.email, store=MemoryStore(), cloud=cloud)
    try:
        with pytest.raises(LoginLimitedError):
            await eufy.async_login()
    finally:
        await eufy.async_close()
    assert cloud.captcha_ids == []


async def test_a_warm_store_holds_a_session_made_before_the_captcha() -> None:
    """Warming seeds a cached session: it meets no captcha, and the captcha stays unsolved."""
    cloud = FakeCloud(captcha_answer="WXYZ")
    store = warm_store(email=SYNTHETIC.email, cloud=cloud)
    eufy = build_eufy_security(email=SYNTHETIC.email, store=store, cloud=cloud)
    try:
        await eufy.async_login()
    finally:
        await eufy.async_close()
    assert cloud.captcha_ids == []
    assert not cloud.captcha_solved
    assert cloud.captcha_answer == "WXYZ"


async def test_without_a_captcha_answer_no_captcha_is_asked() -> None:
    cloud = FakeCloud()
    eufy = build_eufy_security(email=SYNTHETIC.email, store=MemoryStore(), cloud=cloud)
    try:
        await eufy.async_login()
    finally:
        await eufy.async_close()
    assert "captcha" not in cloud.calls
    assert not cloud.captcha_solved


async def _warm_cloud_client(cloud: FakeCloud) -> EufySecurity:
    eufy = build_eufy_security(
        email=SYNTHETIC.email, store=warm_store(email=SYNTHETIC.email, cloud=cloud), cloud=cloud
    )
    await eufy.async_login()
    cloud.calls.clear()
    return eufy


async def test_the_fake_cloud_answers_firmware_checks_per_device() -> None:
    second = "T8160P2000000002"
    cloud = FakeCloud(
        devices=[
            station_device(),
            {**camera_device(), "main_sw_version": "3.4.3.0"},
            {**camera_device(second, channel=1), "main_sw_version": "3.4.3.0"},
        ],
        firmware_offers={SYNTHETIC.camera_sn: "3.5.0.0"},
        firmware_errors={second: 500},
    )
    eufy = await _warm_cloud_client(cloud)
    try:
        checks = await eufy.async_firmware_checks()
    finally:
        await eufy.async_close()

    assert [(c.device_sn, c.outcome) for c in checks] == [
        (SYNTHETIC.station_sn, "current"),
        (SYNTHETIC.camera_sn, "update"),
        (second, "error"),
    ]
    assert checks[1].update is not None
    assert checks[1].update.version_name == "3.5.0.0"
    assert checks[2].error == "CloudApiError"
    assert cloud.calls == [
        f"ota:{redact_serial(SYNTHETIC.station_sn)}",
        f"ota:{redact_serial(SYNTHETIC.camera_sn)}",
        f"ota:{redact_serial(second)}",
    ]


async def test_a_throttle_from_call_errors_holds_off_every_later_call() -> None:
    cloud = FakeCloud()
    eufy = await _warm_cloud_client(cloud)
    cloud.call_errors = [
        RateLimitedError("throttled", retry_after=600.0, code=const.CloudCode.API_REQUEST_LIMIT)
    ]
    try:
        with pytest.raises(RateLimitedError):
            await eufy.cloud.async_fetch_devices()
        status = await eufy.async_cloud_status()
        with pytest.raises(RateLimitedError):
            await eufy.cloud.async_fetch_devices()  # refused locally
    finally:
        await eufy.async_close()
    assert status.request_hold_off == pytest.approx(const.REQUEST_HOLD_OFF_SECONDS, abs=5)
    assert cloud.calls == ["devices"]


async def test_a_call_error_without_a_throttle_code_holds_off_for_its_retry_after() -> None:
    cloud = FakeCloud()
    eufy = await _warm_cloud_client(cloud)
    error = RateLimitedError("throttled", retry_after=60.0)
    cloud.call_errors = [error]
    try:
        with pytest.raises(RateLimitedError) as raised:
            await eufy.cloud.async_fetch_devices()
        status = await eufy.async_cloud_status()
    finally:
        await eufy.async_close()
    assert raised.value is error
    assert status.request_hold_off is not None
    assert 0 < status.request_hold_off <= 60


@pytest.mark.parametrize(
    ("status", "code", "error"),
    [
        (401, const.CloudCode.SESSION_REPLACED, SessionReplacedError),
        (401, None, SessionRejectedError),
        (429, None, RateLimitedError),
        (463, 4404, CloudApiError),
        (500, None, CommunicationError),
    ],
)
def test_a_refusal_is_the_error_the_library_raises_for_that_answer(
    status: int, code: int | None, error: type[Exception]
) -> None:
    assert isinstance(FakeCloud.refusal(status, code), error)


def test_a_success_is_no_refusal() -> None:
    with pytest.raises(ValueError, match="not a refusal"):
        FakeCloud.refusal(200, 0)


async def test_a_served_401_with_the_takeover_code_latches_the_session() -> None:
    cloud = FakeCloud()
    eufy = await _warm_cloud_client(cloud)
    cloud.call_errors = [FakeCloud.refusal(401, const.CloudCode.SESSION_REPLACED)]
    try:
        with pytest.raises(SessionReplacedError):
            await eufy.async_probe_cloud_session()
        assert eufy.session_replaced
    finally:
        await eufy.async_close()
    assert "login" not in cloud.calls


async def test_a_served_401_costs_one_login_and_a_retry() -> None:
    cloud = FakeCloud()
    eufy = await _warm_cloud_client(cloud)
    cloud.call_errors = [FakeCloud.refusal(401)]
    try:
        await eufy.cloud.async_fetch_devices()
    finally:
        await eufy.async_close()
    assert cloud.calls == ["devices", "login", "devices", "houses"]


async def test_a_served_429_holds_off_every_later_call() -> None:
    cloud = FakeCloud()
    eufy = await _warm_cloud_client(cloud)
    cloud.call_errors = [FakeCloud.refusal(429, retry_after=7200.0)]
    try:
        with pytest.raises(RateLimitedError):
            await eufy.cloud.async_fetch_devices()
        status = await eufy.async_cloud_status()
        with pytest.raises(RateLimitedError):
            await eufy.cloud.async_fetch_devices()  # refused locally
    finally:
        await eufy.async_close()
    assert status.request_hold_off == pytest.approx(7200.0, abs=5)  # the longer Retry-After
    assert cloud.calls == ["devices"]


async def test_a_region_without_a_device_list_answers_a_null_list() -> None:
    cloud = FakeCloud()
    eufy = await _warm_cloud_client(cloud)
    try:
        devices = await eufy.cloud.async_list_house_devices("us")
    finally:
        await eufy.async_close()
    assert devices == []
    assert cloud.calls == ["devices@us"]


async def test_a_request_limit_from_the_fake_cloud_holds_off_the_whole_install(
    fake: FakeStation,
) -> None:
    install = InstallState()
    cloud = FakeCloud.for_stations(fake, login_error=RateLimitedError(retry_after=60))
    other_email = "other@example.com"
    first = build_eufy_security(
        email=SYNTHETIC.email, store=MemoryStore(), cloud=cloud, install=install
    )
    other = build_eufy_security(
        email=other_email,
        store=warm_store(email=other_email, cloud=cloud),
        cloud=cloud,
        install=install,
    )
    try:
        with pytest.raises(RateLimitedError):
            await first.async_login()
        status = await other.async_cloud_status()
    finally:
        await first.async_close()
        await other.async_close()
    assert status.request_hold_off is not None
    assert 0 < status.request_hold_off <= 60
    assert cloud.calls == ["login"]


@pytest.mark.parametrize("enc_text", [None, "sha2"])
async def test_every_login_checks_the_account_first(enc_text: str | None) -> None:
    """The check is counted apart from ``calls``, so call lists stay as they were."""
    cloud = FakeCloud(enc_text=enc_text)
    eufy = build_eufy_security(email=SYNTHETIC.email, store=MemoryStore(), cloud=cloud)
    try:
        await eufy.async_login()
    finally:
        await eufy.async_close()
    logins = [call for call in cloud.calls if call.split("@")[0] == "login"]
    assert cloud.account_checks == len(logins) >= 1
    assert logins == cloud.calls


async def test_a_stopped_station_is_the_start_error(
    fake: FakeStation, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(session_module, "DISCOVERY_ATTEMPTS", 1)
    monkeypatch.setattr(session_module, "DISCOVERY_TIMEOUT", 0.3)
    eufy = client_for(fake, FakeCloud.for_stations(fake))
    fake.stop()  # nothing answers on its port
    try:
        await eufy.async_discover()
        errors = await eufy.async_start(push=False)
    finally:
        await eufy.async_close()
    assert {sn: type(err) for sn, err in errors.items()} == {fake.serial: StationUnreachableError}


async def test_a_camera_push_reaches_the_subscriber(fake: FakeStation) -> None:
    cloud = FakeCloud.for_stations(fake)
    eufy = client_for(fake, cloud)
    events: list[Event] = []
    eufy.subscribe(events.append)
    try:
        await eufy.async_discover()
        assert await eufy.async_start(push=False) == {}
        fake.push_camera_event()
        await wait_until(lambda: any(isinstance(e, SecurityEvent) for e in events))
    finally:
        await eufy.async_close()
    push = next(e for e in events if isinstance(e, SecurityEvent))
    assert (push.station_sn, push.device_sn) == (fake.serial, SYNTHETIC.camera_sn)


async def test_a_press_under_the_detections_unique_id_reaches_the_subscriber(
    fake: FakeStation,
) -> None:
    eufy = client_for(fake, FakeCloud.for_stations(fake))
    events: list[Event] = []
    eufy.subscribe(events.append)

    def pushes() -> list[SecurityEvent]:
        return [e for e in events if isinstance(e, SecurityEvent)]

    try:
        await eufy.async_discover()
        assert await eufy.async_start(push=False) == {}
        fake.push_camera_event(
            3102, unique_id="u-rec", session_id="s-1", trigger_time=1_700_000_000_400
        )
        fake.push_camera_event(
            3103, unique_id="u-rec", session_id="s-2", trigger_time=1_700_000_004_300
        )
        fake.push_camera_event(3103, unique_id="u-rec", session_id="s-2")  # a copy
        fake.push_camera_event(3101)  # sent last: delivered once the copy was handled
        await wait_until(lambda: len(pushes()) == 3)
    finally:
        await eufy.async_close()
    person, press, last = pushes()
    assert (person.unique_id, person.session_id, person.event_time_ms) == (
        "u-rec",
        "s-1",
        1_700_000_000_400,
    )
    assert (press.event_type, press.session_id, press.event_time_ms) == (
        3103,
        "s-2",
        1_700_000_004_300,
    )
    assert not press.enriches
    assert (last.event_type, last.unique_id, last.session_id) == (3101, None, None)
    assert last.event_time_ms == 1_700_000_000_000  # the default trigger_time


async def test_a_second_clients_search_leaves_the_live_session_alone(fake: FakeStation) -> None:
    eufy = client_for(fake, FakeCloud.for_stations(fake))
    events: list[Event] = []
    eufy.subscribe(events.append)
    replies: list[bytes] = []

    class Prober(asyncio.DatagramProtocol):
        def datagram_received(self, data: bytes, addr: tuple[str | int, int]) -> None:
            replies.append(data)

    probe, _ = await asyncio.get_running_loop().create_datagram_endpoint(
        Prober, local_addr=("127.0.0.1", 0)
    )
    try:
        await eufy.async_discover()
        assert await eufy.async_start(push=False) == {}
        searches = fake.searches
        probe.sendto(encode_packet(MsgType.LAN_SEARCH), ("127.0.0.1", fake.discovery_port))
        await wait_until(lambda: bool(replies))  # answered, as the firmware does
        assert decode_packet(replies[0])[0] == MsgType.PUNCH_PKT
        assert fake.searches == searches + 1
        fake.push_camera_event()  # the first client's session still delivers
        await wait_until(lambda: any(isinstance(e, SecurityEvent) for e in events))
    finally:
        probe.close()
        await eufy.async_close()
    assert fake.conn_inits == 1  # no reset, no second handshake


async def test_a_store_warmed_with_the_clients_country_needs_no_login() -> None:
    cloud = FakeCloud(country_regions={"DE": "eu"})
    store = warm_store(email=SYNTHETIC.email, cloud=cloud, country="DE")
    eufy = build_eufy_security(email=SYNTHETIC.email, store=store, cloud=cloud, country="DE")
    try:
        await eufy.async_login()
    finally:
        await eufy.async_close()
    assert cloud.calls == []


def test_warming_a_store_leaves_the_planned_call_errors() -> None:
    planned = [CommunicationError("planned for the test")]
    cloud = FakeCloud(call_errors=list(planned))
    warm_store(email=SYNTHETIC.email, cloud=cloud)
    assert cloud.call_errors == planned


async def test_a_paired_cameras_command_under_subheader_0_gets_only_receipt_108(
    fake: FakeStation,
) -> None:
    """A station passes a relayed channel's command on only under that subheader
    channel: under 0 it answers -108 and the camera never sees the zoom."""
    fake.relayed_channels = {2}

    async def credentials(*, refresh: bool, cipher_id: int | None = None) -> P2PCredentials:
        return P2PCredentials(SYNTHETIC.account_id, "user", fake.ecc_private_key_hex)

    session = StationSession(
        SYNTHETIC.station_sn, credentials, host="127.0.0.1", port=fake.discovery_port
    )
    try:
        await session.async_connect()
        waiter = session._add_waiter(
            lambda inbound: inbound.receipt() if inbound.type == FrameType.CMD_TRANSFER else None
        )
        zoom = device_msg(
            SYNTHETIC.account_id, SubCommand.COMMAND_DUAL_CAMERA_ZOOM, {"dstZoom": 4}, channel=2
        )
        session._send_secure(zoom, dev_type=0)  # the subheader names channel 0
        async with asyncio.timeout(2):
            receipt = await waiter.future
        session._remove_waiter(waiter)
    finally:
        await session.async_close()
    assert receipt == RECEIPT_NOT_HANDLED
    assert fake.received_header_channels[-1] == 0
    assert fake.zoom_writes == []


@pytest.mark.parametrize("header", [0xFF, 0])
async def test_a_receipt_echoes_the_requests_subheader_channel(
    fake: FakeStation, header: int
) -> None:
    """Byte 2 of a command receipt repeats the request's subheader channel, as a HomeBase 3's."""

    async def credentials(*, refresh: bool, cipher_id: int | None = None) -> P2PCredentials:
        return P2PCredentials(SYNTHETIC.account_id, "user", fake.ecc_private_key_hex)

    session = StationSession(
        SYNTHETIC.station_sn, credentials, host="127.0.0.1", port=fake.discovery_port
    )
    try:
        await session.async_connect()
        waiter = session._add_waiter(
            lambda inbound: (
                inbound.frame.subheader[2]
                if inbound.type == FrameType.CMD_TRANSFER and inbound.receipt() is not None
                else None
            )
        )
        query = device_msg(SYNTHETIC.account_id, 1307, {"cmd": 11001}, channel=255)
        session._send_secure(query, dev_type=header)
        async with asyncio.timeout(2):
            echoed = await waiter.future
        session._remove_waiter(waiter)
    finally:
        await session.async_close()
    assert fake.received_header_channels == [header]
    assert echoed == header


def test_fake_stations_must_be_started_on_one_port() -> None:
    with pytest.raises(ValueError, match="start every FakeStation"):
        build_eufy_security(
            email=SYNTHETIC.email,
            store=MemoryStore(),
            cloud=FakeCloud(),
            stations={SYNTHETIC.station_sn: FakeStation()},
        )


def test_the_doubles_import_nothing_from_a_test_tree() -> None:
    code = (
        "import sys, anker_eufy_security.testing; "
        "print(' '.join(m for m in sys.modules if m == 'tests' or m.startswith('tests.')))"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    ).stdout.strip()
    assert out == ""


async def test_the_fake_cloud_answers_thing_descriptions_for_the_codes_it_knows() -> None:
    from anker_eufy_security.testing.cloud import range_property, thing_description  # noqa: PLC0415

    td = thing_description("T9999", [range_property("record_time", 10, 120)])
    cloud = FakeCloud(things={"T9999": td})
    eufy = build_eufy_security(
        email=SYNTHETIC.email, store=warm_store(email=SYNTHETIC.email, cloud=cloud), cloud=cloud
    )
    try:
        await eufy.async_login()
        assert await eufy.cloud.async_get_thing_descriptions(["T9999", "T9998"]) == [td]
        cloud.things_error = RateLimitedError(retry_after=60)
        with pytest.raises(RateLimitedError):
            await eufy.cloud.async_get_thing_descriptions(["T9999"])
    finally:
        await eufy.async_close()
    assert cloud.calls == ["things", "things"]


async def test_the_fake_cloud_serves_things_errors_once_each_ahead_of_things_error() -> None:
    cloud = FakeCloud(
        things={},
        things_errors=[CommunicationError("first"), CommunicationError("second")],
        things_error=CommunicationError("standing"),
    )
    eufy = build_eufy_security(
        email=SYNTHETIC.email, store=warm_store(email=SYNTHETIC.email, cloud=cloud), cloud=cloud
    )
    seen: list[str] = []
    try:
        await eufy.async_login()
        for _ in range(3):
            with pytest.raises(CommunicationError) as caught:
                await eufy.cloud.async_get_thing_descriptions(["T9999"])
            seen.append(str(caught.value))
    finally:
        await eufy.async_close()
    assert seen == ["first", "second", "standing"]


async def test_the_fake_cloud_issues_its_mqtt_certificate_and_records_each_request() -> None:
    from anker_eufy_security.testing.mqtt import make_mqtt_pki  # noqa: PLC0415

    pki = make_mqtt_pki()
    cloud = FakeCloud(mqtt_answer=pki.register_answer())
    eufy = build_eufy_security(
        email=SYNTHETIC.email, store=warm_store(email=SYNTHETIC.email, cloud=cloud), cloud=cloud
    )
    try:
        await eufy.async_login()
        certificate = await eufy.cloud.async_register_iot()
        cloud.mqtt_answer = None  # a success without a certificate
        with pytest.raises(ProtocolError):
            await eufy.cloud.async_register_iot()
    finally:
        await eufy.async_close()
    assert certificate.certificate_pem == pki.client_cert_pem
    assert cloud.calls == ["mqtt_register", "mqtt_register"]
    assert cloud.mqtt_requests == [
        (const.mega_host("eu"), True, {}),
        (const.mega_host("eu"), True, {}),
    ]
