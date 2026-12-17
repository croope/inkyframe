#!/usr/bin/env python3
"""
buttons.py — long-running listener for the Inky Impression's four buttons (A is the top one).

    A — refresh the screen, or show the next image in photo / Immich / artwork modes
    B — toggle auto-advance; hold to start (or stop) the demo that cycles through every screen
    C — toggle portrait / landscape
    D — next mode; hold to open (or close) the Status screen

Any button press ends a running demo.

Run it as a service; it also keeps the weather, calendar and other screens fresh, so no timer is needed.
"""

import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from gpiozero import Button  # type: ignore

import config
from controller import Controller


def _bind_hold_button(button: Button, on_short, on_long) -> None:
    """Short press and long press do different things; a hold must not also count as a short press."""
    held = False

    def pressed() -> None:
        nonlocal held
        held = False

    def on_held() -> None:
        nonlocal held
        held = True
        on_long()

    def released() -> None:
        if not held:
            on_short()

    button.when_pressed  = pressed
    button.when_held     = on_held
    button.when_released = released


def run() -> None:
    from inky.auto import auto  # type: ignore
    controller = Controller(auto())

    pins = config.BUTTON_PINS
    hold = config.BUTTON_HOLD_SECONDS
    buttons = [
        Button(pins["A"], pull_up=True, bounce_time=0.1),
        Button(pins["B"], pull_up=True, bounce_time=0.1, hold_time=hold),
        Button(pins["C"], pull_up=True, bounce_time=0.1),
        Button(pins["D"], pull_up=True, bounce_time=0.1, hold_time=hold),
    ]
    buttons[0].when_pressed = controller.refresh_or_next
    buttons[2].when_pressed = controller.toggle_orientation
    _bind_hold_button(buttons[1], controller.toggle_auto_advance, controller.toggle_demo)
    _bind_hold_button(buttons[3], controller.next_mode, controller.toggle_status)

    print("Listening for button presses.")
    signal.pause()


if __name__ == "__main__":
    run()
