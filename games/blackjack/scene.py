"""Blackjack (21) Scene controller."""

from __future__ import annotations

import math

import pygame

from core.scene import AppNavigator, Scene
from core.ui import SCREEN_W
from games.blackjack.renderer import (
    BJFlyingCard,
    BlackjackRenderer,
    BlackjackUIState,
)
from games.blackjack.state import BJPhase, BlackjackGame

DEALER_STEP_DELAY = 0.52


class BlackjackScene(Scene):
    rules_tab = "blackjack"
    show_rules_tabs = False

    def __init__(self, nav: AppNavigator) -> None:
        super().__init__(nav)
        self.game = BlackjackGame()
        self.renderer = BlackjackRenderer(nav.ui_kit)
        self.ui = BlackjackUIState()
        self._dealer_timer: float = 0.0

    def on_enter(self) -> None:
        self.ui.flying_cards.clear()
        self._dealer_timer = 0.0

    def update(self, dt: float) -> None:
        for fc in self.ui.flying_cards:
            fc.elapsed += dt
        self.ui.flying_cards = [fc for fc in self.ui.flying_cards if fc.elapsed < fc.duration]

        if self.ui.toast_timer > 0:
            self.ui.toast_timer = max(0.0, self.ui.toast_timer - dt)

        if self.game.phase == BJPhase.DEALER_TURN:
            self._dealer_timer += dt
            if self._dealer_timer >= DEALER_STEP_DELAY:
                self._dealer_timer = 0.0
                self.game.step_dealer()
                self._consume_events()

    def render(self, screen: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        self.renderer.render(screen, self.game, self.ui, mouse_pos, self.nav.sound.muted)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            k = event.key
            if self.game.phase == BJPhase.BETTING:
                if k in (pygame.K_RETURN, pygame.K_SPACE):
                    self._handle_action("bj_deal")
                elif k == pygame.K_BACKSPACE:
                    self._handle_action("bj_clear")
            elif self.game.phase == BJPhase.PLAYER_TURN:
                if k == pygame.K_h:
                    self._handle_action("bj_hit")
                elif k == pygame.K_s:
                    self._handle_action("bj_stand")
                elif k == pygame.K_d:
                    self._handle_action("bj_double")
                elif k == pygame.K_p:
                    self._handle_action("bj_split")
            elif self.game.phase == BJPhase.SETTLED:
                if k in (pygame.K_RETURN, pygame.K_SPACE):
                    if self.game.chips == 0:
                        self._handle_action("bj_refill_next")
                    else:
                        self._handle_action("bj_quick_next")
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._handle_click(event.pos)

    def _consume_events(self) -> None:
        sx, sy = self.renderer.shoe_pos()
        for ev in self.game.pop_events():
            if ev.kind == "deal" and ev.card is not None:
                self.nav.sound.play("play")
                if ev.target == "dealer":
                    ex, ey = float(SCREEN_W // 2 - 52), 104.0
                    face_down = (
                        len(self.game.dealer_cards) == 2
                        and not self.game.dealer_hole_revealed
                        and ev.card == self.game.dealer_cards[1]
                    )
                else:
                    idx = 1 if ev.target == "hand_1" else 0
                    cx, cy = self.renderer.hand_center(len(self.game.player_hands), idx)
                    ex, ey = float(cx - 52), float(cy - 54)
                    face_down = False
                self.ui.flying_cards.append(
                    BJFlyingCard(
                        card=ev.card,
                        face_down=face_down,
                        start_x=sx,
                        start_y=sy,
                        end_x=ex,
                        end_y=ey,
                    )
                )
            elif ev.kind == "shuffle":
                self.ui.toast_msg = ev.text
                self.ui.toast_timer = 2.4
            elif ev.kind == "blackjack":
                self.nav.sound.play("special")
            elif ev.kind == "win":
                self.nav.sound.play("finish")
            elif ev.kind == "push":
                self.nav.sound.play("clear")
            elif ev.kind in ("lose", "bust"):
                self.nav.sound.play("pass")

    def _handle_click(self, pos: tuple[int, int]) -> None:
        for btn in self.ui.buttons:
            if not btn.disabled and btn.rect.collidepoint(pos):
                self._handle_action(btn.action)
                return

        for chip in self.ui.chip_buttons:
            if chip.disabled:
                continue
            cx, cy = chip.center
            if math.hypot(pos[0] - cx, pos[1] - cy) <= chip.radius:
                if self.game.add_bet(chip.denom):
                    self.nav.sound.play("select")
                else:
                    self.nav.sound.play("error")
                return

    def _handle_action(self, action: str) -> None:
        if action == "go_menu":
            self.nav.switch_to("menu")
        elif action == "open_rules":
            self.nav.open_rules("blackjack", show_tabs=False)
        elif action == "toggle_mute":
            self.nav.sound.toggle_mute()
        elif action == "bj_clear":
            if self.game.clear_bet():
                self.nav.sound.play("pass")
        elif action == "bj_rebet":
            if self.game.apply_rebet():
                self.nav.sound.play("select")
        elif action == "bj_allin":
            if self.game.all_in():
                self.nav.sound.play("special")
        elif action == "bj_refill":
            if self.game.refill_chips():
                self.nav.sound.play("clear")
        elif action == "bj_deal":
            ok, err = self.game.deal()
            if ok:
                self._dealer_timer = 0.0
                self._consume_events()
            else:
                self.ui.toast_msg = err
                self.ui.toast_timer = 1.6
                self.nav.sound.play("error")
        elif action == "bj_hit":
            if self.game.hit():
                self._dealer_timer = 0.0
                self._consume_events()
        elif action == "bj_stand":
            if self.game.stand():
                self._dealer_timer = 0.0
                self._consume_events()
        elif action == "bj_double":
            if self.game.double_down():
                self._dealer_timer = 0.0
                self._consume_events()
        elif action == "bj_split":
            if self.game.split():
                self._dealer_timer = 0.0
                self._consume_events()
        elif action == "bj_quick_next":
            self.game.start_new_hand_betting()
            if self.game.apply_rebet():
                ok, _ = self.game.deal()
                if ok:
                    self._dealer_timer = 0.0
                    self._consume_events()
        elif action == "bj_change_bet":
            self.game.start_new_hand_betting()
            self.nav.sound.play("select")
        elif action == "bj_refill_next":
            self.game.start_new_hand_betting()
            if self.game.refill_chips():
                self.nav.sound.play("clear")
