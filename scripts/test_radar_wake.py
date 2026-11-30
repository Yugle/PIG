# -*- coding: utf-8 -*-
"""HLK-LD2402 毫米波雷达唤醒回正、防抖冷却与 PhysicalRobotHAL.close() 资源释放测试"""

import os
import sys
import threading
import types
from unittest.mock import MagicMock, patch

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from core.hardware_agent import HardwareAgent
import drivers.hal_physical as hp


def _make_agent(radar_presence_wake=True):
    fake_hal = MagicMock()
    fake_hal.cur_pan = 90.0
    fake_hal.cur_tilt = 90.0
    with patch.object(HardwareAgent, "_init_asr", return_value=None), \
         patch.object(HardwareAgent, "_init_tts", return_value=None), \
         patch.object(HardwareAgent, "_init_microphone", return_value=None):
        agent = HardwareAgent(
            config={"simulation": True, "radar_presence_wake": radar_presence_wake},
            memory_manager=MagicMock(),
            skill_manager=MagicMock(),
            evolution_engine=MagicMock(),
            hal=fake_hal,
            face_tracker=MagicMock(),
        )
    return agent, fake_hal


def test_radar_welcome_recovers_to_normal_and_cools_down():
    agent, fake_hal = _make_agent(radar_presence_wake=True)
    agent.radar_detected = False
    poses = []
    done = threading.Event()

    def _on_ev(ev):
        if ev.get("type") == "pose_sync":
            poses.append(ev)
            if ev.get("emotion") == "NORMAL":
                done.set()

    agent.register_event_listener(_on_ev)

    with patch("core.sound_effects.play_sound") as mock_play, \
         patch("core.hardware_agent.time.sleep", return_value=None):
        agent._on_radar_event(True)
        assert done.wait(timeout=2.0), f"radar welcome did not recover: {poses}"

        # 冷却期 (3s) 内快速离席又回来，不应重复播报欢迎音效或抬头
        agent._on_radar_event(False)
        agent._on_radar_event(True)

    mock_play.assert_called_once_with("happy_chirp", async_play=True)
    assert [(p["pan"], p["tilt"], p["emotion"]) for p in poses] == [
        (90, 85, "HAPPY"),
        (90, 90, "NORMAL"),
    ]
    assert fake_hal.set_angles.call_count == 2


def test_radar_wake_respects_disabled_setting():
    agent, fake_hal = _make_agent(radar_presence_wake=False)
    agent.radar_detected = False
    events = []
    agent.register_event_listener(lambda ev: events.append(ev))

    with patch("core.sound_effects.play_sound") as mock_play:
        agent._on_radar_event(True)

    assert agent.radar_detected is True
    assert any(ev.get("type") == "radar_presence" for ev in events)
    assert not any(ev.get("type") == "pose_sync" for ev in events)
    mock_play.assert_not_called()
    fake_hal.set_angles.assert_not_called()


def test_physical_hal_close_cancels_all_gpio_callbacks():
    fake_pi = MagicMock()
    fake_pi.connected = True
    fake_pi.read.return_value = 0
    cb_handles = [MagicMock() for _ in range(6)]
    fake_pi.callback.side_effect = cb_handles

    fake_pigpio = types.SimpleNamespace(
        INPUT=0,
        OUTPUT=1,
        PUD_DOWN=1,
        PUD_UP=2,
        RISING_EDGE=0,
        EITHER_EDGE=2,
        pi=lambda: fake_pi,
    )

    with patch.object(hp, "pigpio", fake_pigpio), \
         patch.object(hp, "spi", lambda **kw: MagicMock()), \
         patch.object(hp, "st7789", lambda ser, **kw: MagicMock()):
        hal = hp.PhysicalRobotHAL(pan_pin=18, tilt_pin=13, bl_pin=16)
        hal.close()

    for cb in cb_handles:
        cb.cancel.assert_called_once()
    assert hal._touch_cb_handle is None
    assert hal._radar_cb_handle is None
    assert hal._btn_cb_handles == []


if __name__ == "__main__":
    test_radar_welcome_recovers_to_normal_and_cools_down()
    test_radar_wake_respects_disabled_setting()
    test_physical_hal_close_cancels_all_gpio_callbacks()
    print("✅ test_radar_wake.py ALL PASSED")
