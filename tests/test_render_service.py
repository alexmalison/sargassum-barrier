"""Validate the limited data crossing from the WebGL viewer to Cycles."""

from urllib.parse import parse_qs

import pytest

from scripts import render_service as service
from scripts.render_view import options

POSE = dict(
    case="case1",
    frame=89,
    leg="O3",
    solo=1,
    water=2,
    hide=["buoys", "net"],
    camera=[46.45, 0.857, -14.546, 50, -0.293, -16.396],
    aspect=0.75,
)


def test_portrait_resolution_and_pose_round_trip():
    query, width = service.request_view(POSE, 1280)
    args = options([query, "--width", str(width)])
    assert (args.width, args.height) == (960, 1280)
    assert args.eye == (46.45, 14.546, 0.857)
    assert args.frame == 89 and args.water == 2 and args.solo and args.leg == "O3"
    assert args.hide == {"buoys", "net"}
    assert parse_qs(query[1:])["case"] == ["case1"]


@pytest.mark.parametrize(
    "update",
    [
        {"output": "other.png"},
        {"case": "../custom"},
        {"case": []},
        {"leg": "O6"},
        {"frame": 241},
        {"frame": True},
        {"camera": [0] * 6},
        {"camera": [0, 0, float("nan"), 1, 2, 3]},
        {"hide": ["missing"]},
        {"hide": "net"},
        {"water": 3},
        {"aspect": 0},
        {"solo": "1"},
    ],
)
def test_only_saved_frames_and_validated_layers(update):
    with pytest.raises(ValueError):
        service.request_view(POSE | update, 1280)


def test_host_and_published_copy(tmp_path):
    address = "http://100.84.70.4:51267"
    cfg = service.Settings(address, 60531)
    with pytest.raises(ValueError):
        service.Settings("http://192.168.1.2:51267", 60531)
    with pytest.raises(ValueError):
        service.Settings(address, 51267)
    with pytest.raises(ValueError, match="separate"):
        service.link_viewer(service.ROOT, cfg.port)
    page = tmp_path / "reports/three.html"
    page.parent.mkdir()
    page.touch()
    service.link_viewer(tmp_path, cfg.port)
    assert f'name="cycles-port" content="{cfg.port}"' in page.read_text()


def test_cold_gpu_retries_on_cpu_and_reuses_successful_frame(monkeypatch):
    attempts = []

    def invoke(command, **kwargs):
        attempts.append(command)
        if "--cuda" in command:
            raise service.subprocess.TimeoutExpired(command, kwargs["timeout"])
        output = service.Path(command[command.index("--output") + 1])
        output.write_bytes(b"cached image")
        return service.subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(service.subprocess, "run", invoke)
    settings = service.Settings("http://100.84.70.4:51267", 60531, cuda=True)
    view = service.request_view(POSE, settings.size)
    service.render.cache_clear()
    try:
        for _ in range(2):
            assert service.render(settings, *view) == b"cached image"
        assert len(attempts) == 2
        assert attempts[0] == [*attempts[1], "--cuda"]
    finally:
        service.render.cache_clear()
