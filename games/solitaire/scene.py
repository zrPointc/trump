"""Klondike Solitaire Scene controller."""

from __future__ import annotations

import math
import time

import pygame

from core.cards import Card
from core.scene import AppNavigator, Scene
from core.ui import SCREEN_H
from games.solitaire.renderer import (
    COL_X,
    SOL_CARD_H,
    SOL_CARD_W,
    DragState,
    SelectedStack,
    SolFlyingCard,
    SolitaireRenderer,
    SolitaireUIState,
)
from games.solitaire.state import SolitaireGame

AUTO_COMPLETE_INTERVAL = 0.085
DOUBLE_CLICK_WINDOW = 0.36


class SolitaireScene(Scene):
    rules_tab = "solitaire"
    show_rules_tabs = False

    def __init__(self, nav: AppNavigator) -> None:
        super().__init__(nav)
        self.game = SolitaireGame(draw_count=1)
        self.renderer = SolitaireRenderer(nav.ui_kit)
        self.ui = SolitaireUIState()
        self._auto_timer: float = 0.0
        self._last_click_key: tuple[str, int, int] | None = None
        self._last_click_time: float = 0.0
        self._victory_celebrated: bool = False

    def on_enter(self) -> None:
        self.ui.drag = None
        self.ui.selected = None
        self.ui.hint = None
        self.ui.hint_timer = 0.0

    def on_exit(self) -> None:
        self.ui.drag = None
        self.ui.selected = None
        self.game.auto_completing = False

    def update(self, dt: float) -> None:
        if not self.game.won and self.game.moves > 0:
            self.game.elapsed_seconds += dt

        if self.ui.hint_timer > 0:
            self.ui.hint_timer = max(0.0, self.ui.hint_timer - dt)
            if self.ui.hint_timer == 0:
                self.ui.hint = None

        if self.ui.status_timer > 0:
            self.ui.status_timer = max(0.0, self.ui.status_timer - dt)

        for fc in self.ui.flying_cards:
            fc.elapsed += dt
        self.ui.flying_cards = [fc for fc in self.ui.flying_cards if fc.elapsed < fc.duration]

        if self.game.auto_completing and not self.game.won:
            self._auto_timer += dt
            if self._auto_timer >= AUTO_COMPLETE_INTERVAL:
                self._auto_timer = 0.0
                if self._step_auto_complete() is None:
                    self.game.auto_completing = False

        if self.game.won and not self._victory_celebrated:
            self._victory_celebrated = True
            self.renderer.spawn_confetti(self.ui)
            self.nav.sound.play("finish")

        if self.game.won:
            for p in self.ui.confetti:
                p.x += p.vx * dt
                p.y += p.vy * dt
                p.angle += p.spin * dt
                if p.y > SCREEN_H + 20:
                    p.y = -20.0

    def render(self, screen: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        self.renderer.render(screen, self.game, self.ui, mouse_pos, self.nav.sound.muted)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.ui.selected = None
                self.ui.drag = None
                self.ui.hint = None
            elif event.key in (pygame.K_z, pygame.K_u):
                self._handle_action("sol_undo")
            elif event.key == pygame.K_h:
                self._handle_action("sol_hint")
            elif event.key == pygame.K_n:
                self._handle_action("sol_new")
            elif event.key == pygame.K_SPACE and self.game.can_auto_complete():
                self._handle_action("auto_complete")
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                self._handle_mouse_down(event.pos)
            elif event.button == 3:
                self._handle_right_click(event.pos)
        elif event.type == pygame.MOUSEMOTION:
            if self.ui.drag is not None:
                d = self.ui.drag
                d.mouse_x, d.mouse_y = event.pos
                if not d.is_dragging:
                    dist = math.hypot(d.mouse_x - d.start_mouse_x, d.mouse_y - d.start_mouse_y)
                    if dist >= 7.0:
                        d.is_dragging = True
                        self.ui.selected = None
                        self.ui.hint = None
        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button == 1 and self.ui.drag is not None:
                self._handle_mouse_up(event.pos)

    def _step_auto_complete(self) -> tuple[Card, int, int] | None:
        ys_map = {
            col_idx: self.renderer.tableau_card_positions(self.game, col_idx)
            for col_idx in range(7)
        }
        res = self.game.step_auto_complete()
        if res is None:
            return None
        card, src_col, dst_f = res
        sx = float(COL_X[src_col])
        sy = float(ys_map[src_col][-1]) if ys_map[src_col] else 246.0
        ex, ey = self.renderer.foundation_pos(dst_f)
        self.ui.flying_cards.append(
            SolFlyingCard(card=card, start_x=sx, start_y=sy, end_x=float(ex), end_y=float(ey))
        )
        self.nav.sound.play("clear")
        return res

    def _show_status(self, msg: str, duration: float = 2.0) -> None:
        self.ui.status_msg = msg
        self.ui.status_timer = duration

    def _new_game(self, draw_count: int | None = None) -> None:
        self.game.new_game(draw_count=draw_count)
        self.ui.drag = None
        self.ui.selected = None
        self.ui.hint = None
        self.ui.hint_timer = 0.0
        self.ui.flying_cards.clear()
        self.ui.confetti.clear()
        self._victory_celebrated = False
        self.nav.sound.play("play")

    def _handle_action(self, action: str) -> None:
        if action == "go_menu":
            self.nav.switch_to("menu")
        elif action == "open_rules":
            self.nav.open_rules("solitaire", show_tabs=False)
        elif action == "toggle_mute":
            self.nav.sound.toggle_mute()
        elif action == "sol_new":
            self._new_game()
        elif action == "sol_toggle_draw":
            next_draw = 3 if self.game.draw_count == 1 else 1
            self._new_game(draw_count=next_draw)
            self._show_status(f"{next_draw}枚引きモードで新しいゲームを開始しました")
        elif action == "sol_undo":
            if self.game.undo():
                self.ui.selected = None
                self.ui.drag = None
                self.ui.hint = None
                self.nav.sound.play("pass")
            else:
                self.nav.sound.play("error")
        elif action == "sol_hint":
            hint = self.game.get_hint()
            if hint is not None:
                self.ui.hint = hint
                self.ui.hint_timer = 3.2
                self.nav.sound.play("select")
            else:
                self._show_status("有効な手が見つかりません（戻すか新規ゲームをお試しください）", 2.8)
                self.nav.sound.play("error")
        elif action == "auto_complete":
            if self.game.can_auto_complete():
                self.ui.selected = None
                self.ui.drag = None
                self.ui.hint = None
                self.game.auto_completing = True
                self._auto_timer = AUTO_COMPLETE_INTERVAL
                self.nav.sound.play("special")

    def _tableau_hit(self, pos: tuple[int, int]) -> tuple[int, int, pygame.Rect] | None:
        for col_idx, row_idx, rect in reversed(self.ui.tableau_card_rects):
            if rect.collidepoint(pos):
                return col_idx, row_idx, rect
        return None

    def _handle_right_click(self, pos: tuple[int, int]) -> None:
        if self.game.won or self.game.auto_completing:
            return
        self.ui.selected = None
        self.ui.drag = None

        if self.ui.waste_top_rect is not None and self.ui.waste_top_rect.collidepoint(pos):
            ok, dest = self.game.try_smart_move_from_waste()
            if ok:
                self.ui.hint = None
                self.nav.sound.play("clear" if dest == "foundation" else "play")
            else:
                self.nav.sound.play("error")
            return

        hit = self._tableau_hit(pos)
        if hit is not None:
            col_idx, row_idx, _ = hit
            ok, dest = self.game.try_smart_move_from_tableau(col_idx, row_idx)
            if ok:
                self.ui.hint = None
                self.nav.sound.play("clear" if dest == "foundation" else "play")
            else:
                self.nav.sound.play("error")

    def _handle_mouse_down(self, pos: tuple[int, int]) -> None:
        for btn in self.ui.buttons:
            if not btn.disabled and btn.rect.collidepoint(pos):
                self._handle_action(btn.action)
                return

        if self.game.won or self.game.auto_completing:
            return

        if self.ui.stock_rect.collidepoint(pos):
            self.ui.selected = None
            self.ui.hint = None
            if self.game.draw_from_stock():
                self.nav.sound.play("play")
            else:
                self.nav.sound.play("error")
            return

        if self.ui.waste_top_rect is not None and self.ui.waste_top_rect.collidepoint(pos):
            if self.game.waste:
                r = self.ui.waste_top_rect
                self.ui.drag = DragState(
                    source_kind="waste",
                    source_index=0,
                    card_index=len(self.game.waste) - 1,
                    cards=[self.game.waste[-1]],
                    offset_x=pos[0] - r.x,
                    offset_y=pos[1] - r.y,
                    mouse_x=float(pos[0]),
                    mouse_y=float(pos[1]),
                    start_mouse_x=float(pos[0]),
                    start_mouse_y=float(pos[1]),
                )
            return

        for f_idx, f_rect in enumerate(self.ui.foundation_rects):
            if f_rect.collidepoint(pos):
                if self.ui.selected is not None and len(self.ui.selected.cards) == 1:
                    if self._try_move_selected_to_foundation(f_idx):
                        return
                pile = self.game.foundations[f_idx]
                if pile:
                    self.ui.drag = DragState(
                        source_kind="foundation",
                        source_index=f_idx,
                        card_index=len(pile) - 1,
                        cards=[pile[-1]],
                        offset_x=pos[0] - f_rect.x,
                        offset_y=pos[1] - f_rect.y,
                        mouse_x=float(pos[0]),
                        mouse_y=float(pos[1]),
                        start_mouse_x=float(pos[0]),
                        start_mouse_y=float(pos[1]),
                    )
                else:
                    self.ui.selected = None
                return

        hit = self._tableau_hit(pos)
        if hit is not None:
            col_idx, row_idx, rect = hit
            col = self.game.tableau[col_idx]
            cards = [sc.card for sc in col[row_idx:]]
            self.ui.drag = DragState(
                source_kind="tableau",
                source_index=col_idx,
                card_index=row_idx,
                cards=cards,
                offset_x=pos[0] - rect.x,
                offset_y=pos[1] - rect.y,
                mouse_x=float(pos[0]),
                mouse_y=float(pos[1]),
                start_mouse_x=float(pos[0]),
                start_mouse_y=float(pos[1]),
            )
            return

        for col_idx, slot_rect in enumerate(self.ui.tableau_slot_rects):
            if slot_rect.collidepoint(pos) and not self.game.tableau[col_idx]:
                if self.ui.selected is not None:
                    self._try_move_selected_to_tableau(col_idx)
                return

        self.ui.selected = None

    def _try_move_selected_to_foundation(self, f_idx: int) -> bool:
        sel = self.ui.selected
        if sel is None or len(sel.cards) != 1:
            return False
        moved = False
        if sel.source_kind == "waste":
            moved = self.game.move_waste_to_foundation(f_idx)
        elif sel.source_kind == "tableau":
            moved = self.game.move_tableau_to_foundation(sel.source_index, f_idx)
        if moved:
            self.ui.selected = None
            self.ui.hint = None
            self.nav.sound.play("clear")
        return moved

    def _try_move_selected_to_tableau(self, dst_col: int) -> bool:
        sel = self.ui.selected
        if sel is None:
            return False
        moved = False
        if sel.source_kind == "waste":
            moved = self.game.move_waste_to_tableau(dst_col)
        elif sel.source_kind == "tableau":
            moved = self.game.move_tableau_to_tableau(sel.source_index, sel.card_index, dst_col)
        elif sel.source_kind == "foundation":
            moved = self.game.move_foundation_to_tableau(sel.source_index, dst_col)
        if moved:
            self.ui.selected = None
            self.ui.hint = None
            self.nav.sound.play("play")
        return moved

    def _handle_mouse_up(self, pos: tuple[int, int]) -> None:
        drag = self.ui.drag
        self.ui.drag = None
        if drag is None:
            return

        if drag.is_dragging:
            card_rect = pygame.Rect(
                int(pos[0] - drag.offset_x),
                int(pos[1] - drag.offset_y),
                SOL_CARD_W,
                SOL_CARD_H,
            )
            best_area = 0
            best_target: tuple[str, int] | None = None

            if len(drag.cards) == 1:
                for f_idx, f_rect in enumerate(self.ui.foundation_rects):
                    if drag.source_kind == "foundation" and drag.source_index == f_idx:
                        continue
                    if not self.game.can_place_on_foundation(drag.cards[0], f_idx):
                        continue
                    inter = card_rect.clip(f_rect)
                    area = inter.w * inter.h
                    if area > best_area:
                        best_area = area
                        best_target = ("foundation", f_idx)

            for col_idx, slot_rect in enumerate(self.ui.tableau_slot_rects):
                if drag.source_kind == "tableau" and drag.source_index == col_idx:
                    continue
                if not self.game.can_place_on_tableau(drag.cards[0], col_idx):
                    continue
                drop_rect = slot_rect.inflate(14, 24)
                inter = card_rect.clip(drop_rect)
                area = inter.w * inter.h
                if area > best_area:
                    best_area = area
                    best_target = ("tableau", col_idx)

            if best_target is not None:
                kind, idx = best_target
                self.ui.selected = SelectedStack(
                    source_kind=drag.source_kind,
                    source_index=drag.source_index,
                    card_index=drag.card_index,
                    cards=drag.cards,
                )
                if kind == "foundation":
                    self._try_move_selected_to_foundation(idx)
                else:
                    self._try_move_selected_to_tableau(idx)
            else:
                self.nav.sound.play("error")
            return

        now = time.monotonic()
        click_key = (drag.source_kind, drag.source_index, drag.card_index)
        is_double = (
            self._last_click_key == click_key
            and (now - self._last_click_time) <= DOUBLE_CLICK_WINDOW
        )
        self._last_click_key = click_key
        self._last_click_time = now

        if is_double:
            self._last_click_key = None
            self.ui.selected = None
            ok, dest = False, ""
            if drag.source_kind == "waste":
                ok, dest = self.game.try_smart_move_from_waste()
            elif drag.source_kind == "tableau":
                ok, dest = self.game.try_smart_move_from_tableau(drag.source_index, drag.card_index)
            if ok:
                self.ui.hint = None
                self.nav.sound.play("clear" if dest == "foundation" else "play")
            else:
                self.nav.sound.play("error")
            return

        if self.ui.selected is not None:
            sel = self.ui.selected
            if (
                sel.source_kind == drag.source_kind
                and sel.source_index == drag.source_index
                and sel.card_index == drag.card_index
            ):
                self.ui.selected = None
                self.nav.sound.play("select")
                return
            if drag.source_kind == "tableau" and self._try_move_selected_to_tableau(drag.source_index):
                return

        self.ui.selected = SelectedStack(
            source_kind=drag.source_kind,
            source_index=drag.source_index,
            card_index=drag.card_index,
            cards=drag.cards,
        )
        self.nav.sound.play("select")
