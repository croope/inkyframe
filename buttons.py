#!/usr/bin/env python3
"""
buttons.py — long-running listener for the Inky Impression's four buttons (A is the top one).

    A — refresh the screen, or show the next image in photo / Immich / artwork modes
    B — toggle auto-advance
    C — toggle portrait / landscape
    D — next mode; hold to open (or close) the Status screen

Run it as a service; it also keeps the weather, calendar and other screens fresh, so no timer is needed.
"""

import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from gpiozero import Button  # type: ignore

import config
from controller import Controller


def _bind_mode_button(button: Button, controller: Controller) -> None:
    """Short press = next mode, long press = Status; a hold must not also count as a short press."""
    held = False

    def pressed() -> None:
        nonlocal held
        held = False

    def on_held() -> None:
        nonlocal held
        held = True
        controller.toggle_status()

    def released() -> None:
        if not held:
            controller.next_mode()

    button.when_pressed  = pressed
    button.when_held     = on_held
    button.when_released = released


def run() -> None:
    from inky.auto import auto  # type: ignore
    controller = Controller(auto())

    pins = config.BUTTON_PINS
    buttons = [
        Button(pins["A"], pull_up=True, bounce_time=0.1),
        Button(pins["B"], pull_up=True, bounce_time=0.1),
        Button(pins["C"], pull_up=True, bounce_time=0.1),
        Button(pins["D"], pull_up=True, bounce_time=0.1, hold_time=config.BUTTON_HOLD_SECONDS),
    ]
    buttons[0].when_pressed = controller.refresh_or_next
    buttons[1].when_pressed = controller.toggle_auto_advance
    buttons[2].when_pressed = controller.toggle_orientation
    _bind_mode_button(buttons[3], controller)

    print("Listening for button presses.")
    signal.pause()


if __name__ == "__main__":
    run()
