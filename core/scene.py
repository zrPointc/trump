"""Common Scene interface and AppNavigator protocol."""

from __future__ import annotations

from typing import Protocol

import pygame

from core.sound import SoundManager
from core.ui import CardUI


class AppNavigator(Protocol):
    ui_kit: CardUI
    sound: SoundManager

    def switch_to(self, scene_key: str) -> None: ...

    def open_rules(self, tab: str, show_tabs: bool = False) -> None: ...

    def quit_app(self) -> None: ...


class Scene:
    """Base interface implemented by the Menu and every card game scene."""

    rules_tab: str = "daifugo"
    show_rules_tabs: bool = False

    def __init__(self, nav: AppNavigator) -> None:
        self.nav = nav

    def on_enter(self) -> None:
        """Called when the scene becomes active."""

    def on_exit(self) -> None:
        """Called before leaving the scene."""

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle a single Pygame event."""

    def update(self, dt: float) -> None:
        """Advance animations, timers, and AI."""

    def render(self, screen: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        """Render the current scene onto `screen`."""
