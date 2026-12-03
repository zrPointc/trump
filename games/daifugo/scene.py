"""Daifugo Scene controller."""

from __future__ import annotations

import pygame

from core.cards import Card
from core.scene import AppNavigator, Scene
from core.ui import SCREEN_W
from games.daifugo.renderer import (
    DaifugoRenderer,
    DaifugoUIState,
    FloatingBanner,
    FlyingCard,
)
from games.daifugo.state import DaifugoGame, Phase

CPU_THINK_DELAY = 0.68


class DaifugoScene(Scene):
    rules_tab = "daifugo"
    show_rules_tabs = False

    def __init__(self, nav: AppNavigator) -> None:
        super().__init__(nav)
        self.game = DaifugoGame()
        self.renderer = DaifugoRenderer(nav.ui_kit)
        self.ui = DaifugoUIState()
        self.cpu_timer: float = 0.0

    def on_enter(self) -> None:
        self.game.phase = Phase.TITLE
        self.ui.selected_cards.clear()
        self.ui.banners.clear()
        self.ui.flying_cards.clear()
        self.cpu_timer = 0.0

    def update(self, dt: float) -> None:
        for fc in self.ui.flying_cards:
            fc.elapsed += dt
        self.ui.flying_cards = [fc for fc in self.ui.flying_cards if fc.elapsed < fc.duration]

        for b in self.ui.banners:
            b.elapsed += dt
        self.ui.banners = [b for b in self.ui.banners if b.elapsed < b.duration]

        if self.ui.flash_error_timer > 0:
            self.ui.flash_error_timer = max(0.0, self.ui.flash_error_timer - dt)

        mouse_pos = pygame.mouse.get_pos()
        self.ui.hovered_card = self._card_at_pos(mouse_pos)
        selected_set = set(self.ui.selected_cards)
        hand_set = set(self.game.players[0].hand)

        if any(c not in hand_set for c in self.ui.selected_cards):
            self.ui.selected_cards = [c for c in self.ui.selected_cards if c in hand_set]
            selected_set = set(self.ui.selected_cards)

        for c in list(self.ui.card_lift.keys()):
            if c not in hand_set:
                del self.ui.card_lift[c]

        for c in self.game.players[0].hand:
            target = 26.0 if c in selected_set else (10.0 if c == self.ui.hovered_card else 0.0)
            cur = self.ui.card_lift.get(c, 0.0)
            self.ui.card_lift[c] = cur + (target - cur) * min(1.0, dt * 18.0)

        if self.game.phase == Phase.PLAYING:
            cur_player = self.game.players[self.game.current_turn]
            if not cur_player.is_human and not cur_player.finished:
                self.cpu_timer += dt
                if self.cpu_timer >= CPU_THINK_DELAY:
                    self.cpu_timer = 0.0
                    self.game.step_cpu_turn()
                    self._consume_events()
            else:
                self.cpu_timer = 0.0

    def render(self, screen: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        self.renderer.render(screen, self.game, self.ui, mouse_pos, self.nav.sound.muted)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            key = event.key
            if key == pygame.K_ESCAPE:
                if self.ui.selected_cards:
                    self.ui.selected_cards.clear()
                    self.nav.sound.play("select")
            elif self.game.phase == Phase.PLAYING and self.game.current_turn == 0:
                if key in (pygame.K_RETURN, pygame.K_SPACE):
                    self._attempt_human_play()
                elif key == pygame.K_p:
                    self._attempt_human_pass()
            elif self.game.phase == Phase.EXCHANGE and key in (pygame.K_RETURN, pygame.K_SPACE):
                self._handle_action("confirm_exchange")
            elif self.game.phase == Phase.ROUND_OVER and key in (pygame.K_RETURN, pygame.K_SPACE):
                self._handle_action("next_round")
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                self._handle_left_click(event.pos)
            elif event.button == 3:
                if self.ui.selected_cards:
                    self.ui.selected_cards.clear()
                    self.nav.sound.play("select")

    def _consume_events(self) -> None:
        for ev in self.game.pop_events():
            if ev.kind == "play":
                self.nav.sound.play("play")
                sx, sy = self.renderer.player_anchor(ev.player_index)
                n = len(ev.cards)
                spacing = 44
                total_w = (n - 1) * spacing
                for i, c in enumerate(ev.cards):
                    ex = SCREEN_W / 2 - total_w / 2 + i * spacing
                    ey = 340.0
                    self.ui.flying_cards.append(
                        FlyingCard(card=c, start_x=sx, start_y=sy, end_x=ex, end_y=ey)
                    )
            elif ev.kind == "pass":
                self.nav.sound.play("pass")
            elif ev.kind == "clear":
                self.nav.sound.play("clear")
            elif ev.kind == "banner":
                self.ui.banners.append(FloatingBanner(text=ev.text, color=ev.color))
                if any(k in ev.text for k in ("革命", "8切り", "スペ3", "都落ち", "反則")):
                    self.nav.sound.play("special")
            elif ev.kind == "finish":
                self.nav.sound.play("finish")
            elif ev.kind == "round_over":
                self.ui.selected_cards.clear()
                self.nav.sound.play("finish")

    def _card_at_pos(self, pos: tuple[int, int]) -> Card | None:
        for card, rect in reversed(self.ui.human_card_rects):
            if rect.collidepoint(pos):
                return card
        return None

    def _show_error(self, msg: str) -> None:
        self.ui.flash_error = msg
        self.ui.flash_error_timer = 1.6
        self.nav.sound.play("error")

    def _handle_left_click(self, pos: tuple[int, int]) -> None:
        for btn in self.ui.buttons:
            if not btn.disabled and btn.rect.collidepoint(pos):
                self._handle_action(btn.action)
                return

        can_select = self.game.phase == Phase.PLAYING or (
            self.game.phase == Phase.EXCHANGE
            and self.game.exchange_summary is not None
            and self.game.exchange_summary.waiting_for_human
        )
        if can_select:
            clicked = self._card_at_pos(pos)
            if clicked is not None:
                if clicked in self.ui.selected_cards:
                    self.ui.selected_cards.remove(clicked)
                else:
                    if (
                        self.game.phase == Phase.EXCHANGE
                        and self.game.exchange_summary is not None
                        and len(self.ui.selected_cards) >= self.game.exchange_summary.need_to_give
                    ):
                        self.ui.selected_cards.pop(0)
                    self.ui.selected_cards.append(clicked)
                self.nav.sound.play("select")

    def _attempt_human_play(self) -> None:
        if not self.ui.selected_cards:
            self._show_error("出すカードを選択してください")
            return
        ok, err = self.game.submit_play(0, list(self.ui.selected_cards))
        if ok:
            self.ui.selected_cards.clear()
            self.cpu_timer = 0.0
            self._consume_events()
        else:
            self._show_error(err)

    def _attempt_human_pass(self) -> None:
        ok, err = self.game.submit_pass(0)
        if ok:
            self.ui.selected_cards.clear()
            self.cpu_timer = 0.0
            self._consume_events()
        else:
            self._show_error(err)

    def _handle_action(self, action: str) -> None:
        rules = self.game.rules
        if action == "go_menu":
            self.nav.switch_to("menu")
        elif action == "open_rules":
            self.nav.open_rules("daifugo", show_tabs=False)
        elif action == "toggle_mute":
            self.nav.sound.toggle_mute()
        elif action == "toggle_joker":
            rules.joker_count = (rules.joker_count + 1) % 3
            self.nav.sound.play("select")
        elif action == "toggle_revolution":
            rules.revolution = not rules.revolution
            self.nav.sound.play("select")
        elif action == "toggle_eight_giri":
            rules.eight_giri = not rules.eight_giri
            self.nav.sound.play("select")
        elif action == "toggle_stairs":
            rules.stairs = not rules.stairs
            self.nav.sound.play("select")
        elif action == "toggle_shibari":
            rules.shibari = not rules.shibari
            self.nav.sound.play("select")
        elif action == "toggle_spade3":
            rules.spade3_return = not rules.spade3_return
            self.nav.sound.play("select")
        elif action == "toggle_miyako":
            rules.miyako_ochi = not rules.miyako_ochi
            self.nav.sound.play("select")
        elif action == "toggle_foul":
            rules.foul_finish = not rules.foul_finish
            self.nav.sound.play("select")
        elif action == "start_game":
            self.ui.selected_cards.clear()
            self.ui.banners.clear()
            self.ui.flying_cards.clear()
            self.game.reset_match()
            self.cpu_timer = 0.0
            self.nav.sound.play("play")
            self._consume_events()
        elif action == "go_title":
            self.ui.selected_cards.clear()
            self.ui.banners.clear()
            self.ui.flying_cards.clear()
            self.game.phase = Phase.TITLE
            self.nav.sound.play("select")
        elif action == "play":
            self._attempt_human_play()
        elif action == "pass":
            self._attempt_human_pass()
        elif action == "clear_sel":
            self.ui.selected_cards.clear()
            self.nav.sound.play("select")
        elif action == "toggle_sort":
            self.game.toggle_human_sort()
            self.nav.sound.play("select")
        elif action == "confirm_exchange":
            ok, err = self.game.complete_human_exchange(list(self.ui.selected_cards))
            if ok:
                self.ui.selected_cards.clear()
                self.cpu_timer = 0.0
                self.nav.sound.play("clear")
                self._consume_events()
            else:
                self._show_error(err)
        elif action == "next_round":
            self.ui.selected_cards.clear()
            self.ui.banners.clear()
            self.ui.flying_cards.clear()
            self.game.start_new_round()
            self.cpu_timer = 0.0
            self.nav.sound.play("play")
            self._consume_events()
