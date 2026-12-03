"""Pygame renderer for Klondike Solitaire using shared core.ui.CardUI."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import pygame

from core.cards import Card, Suit
from core.ui import (
    GOLD,
    GOLD_BRIGHT,
    MUTED_TEXT,
    PANEL_BG,
    WHITE,
    Button,
    CardUI,
    draw_suit_symbol,
)
from games.solitaire.state import MoveHint, SolitaireGame

SOL_CARD_W = 104
SOL_CARD_H = 146
COL_X = [138 + i * 150 for i in range(7)]
TOP_ROW_Y = 74
TABLEAU_Y = 246


@dataclass
class DragState:
    source_kind: str
    source_index: int
    card_index: int
    cards: list[Card]
    offset_x: float
    offset_y: float
    mouse_x: float
    mouse_y: float
    start_mouse_x: float
    start_mouse_y: float
    is_dragging: bool = False


@dataclass
class SelectedStack:
    source_kind: str
    source_index: int
    card_index: int
    cards: list[Card]


@dataclass
class SolFlyingCard:
    card: Card
    start_x: float
    start_y: float
    end_x: float
    end_y: float
    elapsed: float = 0.0
    duration: float = 0.18


@dataclass
class ConfettiParticle:
    x: float
    y: float
    vx: float
    vy: float
    color: tuple[int, int, int]
    size: int
    angle: float
    spin: float


@dataclass
class SolitaireUIState:
    drag: DragState | None = None
    selected: SelectedStack | None = None
    hint: MoveHint | None = None
    hint_timer: float = 0.0
    status_msg: str = ""
    status_timer: float = 0.0
    flying_cards: list[SolFlyingCard] = field(default_factory=list)
    confetti: list[ConfettiParticle] = field(default_factory=list)
    buttons: list[Button] = field(default_factory=list)
    stock_rect: pygame.Rect = field(default_factory=lambda: pygame.Rect(COL_X[0], TOP_ROW_Y, SOL_CARD_W, SOL_CARD_H))
    waste_top_rect: pygame.Rect | None = None
    foundation_rects: list[pygame.Rect] = field(default_factory=list)
    tableau_slot_rects: list[pygame.Rect] = field(default_factory=list)
    tableau_card_rects: list[tuple[int, int, pygame.Rect]] = field(default_factory=list)


class SolitaireRenderer:
    """Draws the Klondike Solitaire board, cards, drag overlays, hints, and victory screen."""

    def __init__(self, ui_kit: CardUI) -> None:
        self.ui_kit = ui_kit
        self.width = ui_kit.width
        self.height = ui_kit.height

    def foundation_pos(self, f_idx: int) -> tuple[int, int]:
        return COL_X[3 + f_idx], TOP_ROW_Y

    def tableau_card_positions(self, game: SolitaireGame, col_idx: int) -> list[int]:
        col = game.tableau[col_idx]
        if not col:
            return []
        max_bottom = self.height - 26
        down_step = 18
        up_step = 32

        down_count = sum(1 for sc in col[:-1] if not sc.face_up)
        up_count = sum(1 for sc in col[:-1] if sc.face_up)
        total_h = down_count * down_step + up_count * up_step + SOL_CARD_H
        avail_h = max_bottom - TABLEAU_Y

        if total_h > avail_h and (down_count + up_count) > 0:
            if up_count > 0:
                rem = avail_h - SOL_CARD_H - down_count * down_step
                up_step = max(18, rem // up_count)
            total_h = down_count * down_step + up_count * up_step + SOL_CARD_H
            if total_h > avail_h and down_count > 0:
                rem = avail_h - SOL_CARD_H - up_count * up_step
                down_step = max(10, rem // down_count)

        ys: list[int] = []
        y = TABLEAU_Y
        for sc in col:
            ys.append(y)
            y += up_step if sc.face_up else down_step
        return ys

    def spawn_confetti(self, ui: SolitaireUIState, count: int = 90) -> None:
        colors = [
            (255, 215, 70),
            (255, 95, 110),
            (110, 235, 165),
            (110, 195, 255),
            (215, 130, 255),
            (255, 165, 85),
        ]
        ui.confetti.clear()
        for _ in range(count):
            ui.confetti.append(
                ConfettiParticle(
                    x=random.uniform(120, self.width - 120),
                    y=random.uniform(-220, 80),
                    vx=random.uniform(-75, 75),
                    vy=random.uniform(90, 230),
                    color=random.choice(colors),
                    size=random.randint(6, 12),
                    angle=random.uniform(0, math.tau),
                    spin=random.uniform(-5, 5),
                )
            )

    def _draw_empty_slot(
        self,
        screen: pygame.Surface,
        rect: pygame.Rect,
        label: str = "",
        suit_watermark: Suit | None = None,
        highlight: bool = False,
    ) -> None:
        surf = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        fill = (22, 92, 62, 130) if highlight else (10, 44, 30, 125)
        border = (110, 235, 255, 235) if highlight else (86, 146, 114, 175)
        pygame.draw.rect(surf, fill, surf.get_rect(), border_radius=10)
        pygame.draw.rect(surf, border, surf.get_rect(), width=3 if highlight else 2, border_radius=10)
        screen.blit(surf, rect.topleft)

        if suit_watermark is not None:
            draw_suit_symbol(screen, suit_watermark, rect.centerx, rect.centery, 24, (42, 112, 78))
        elif label:
            lbl = self.ui_kit.font(26, bold=True).render(label, True, (68, 138, 100))
            screen.blit(lbl, lbl.get_rect(center=rect.center))

    def _draw_card_with_shadow(
        self,
        screen: pygame.Surface,
        card: Card,
        x: int,
        y: int,
        border_color: tuple[int, int, int] | None = None,
        elevated: bool = False,
    ) -> None:
        shadow = pygame.Surface((SOL_CARD_W, SOL_CARD_H), pygame.SRCALPHA)
        alpha = 125 if elevated else 75
        dx, dy = (8, 12) if elevated else (3, 5)
        pygame.draw.rect(shadow, (0, 0, 0, alpha), shadow.get_rect(), border_radius=10)
        screen.blit(shadow, (x + dx, y + dy))

        surf = self.ui_kit.get_card_surface(card, SOL_CARD_W, SOL_CARD_H, highlight_two=False)
        screen.blit(surf, (x, y))
        if border_color is not None:
            pygame.draw.rect(screen, border_color, pygame.Rect(x, y, SOL_CARD_W, SOL_CARD_H), width=3, border_radius=10)

    def render(
        self,
        screen: pygame.Surface,
        game: SolitaireGame,
        ui: SolitaireUIState,
        mouse_pos: tuple[int, int],
        muted: bool,
    ) -> None:
        ui.buttons.clear()
        ui.foundation_rects.clear()
        ui.tableau_slot_rects.clear()
        ui.tableau_card_rects.clear()
        ui.waste_top_rect = None

        screen.blit(self.ui_kit.table_bg, (0, 0))
        self._render_top_bar(screen, game, ui, mouse_pos, muted)

        hint = ui.hint if ui.hint_timer > 0 else None
        drag = ui.drag if (ui.drag is not None and ui.drag.is_dragging) else None

        # Stock pile
        stock_rect = pygame.Rect(COL_X[0], TOP_ROW_Y, SOL_CARD_W, SOL_CARD_H)
        ui.stock_rect = stock_rect
        stock_hint = hint is not None and hint.source_kind == "stock"

        if game.stock:
            back = self.ui_kit.get_card_back_surface(SOL_CARD_W, SOL_CARD_H)
            layers = min(3, (len(game.stock) + 7) // 8)
            for l_idx in range(layers):
                screen.blit(back, (stock_rect.x - l_idx * 2, stock_rect.y - l_idx * 2))
            if stock_hint:
                pygame.draw.rect(screen, (110, 235, 255), stock_rect, width=3, border_radius=10)

            cnt_s = self.ui_kit.font(14, bold=True).render(str(len(game.stock)), True, WHITE)
            badge = pygame.Rect(stock_rect.right - 32, stock_rect.bottom - 26, 28, 22)
            pygame.draw.rect(screen, (16, 40, 30), badge, border_radius=8)
            pygame.draw.rect(screen, GOLD, badge, width=1, border_radius=8)
            screen.blit(cnt_s, cnt_s.get_rect(center=badge.center))
        else:
            self._draw_empty_slot(screen, stock_rect, label="↻", highlight=stock_hint)

        # Waste pile
        waste_base = pygame.Rect(COL_X[1], TOP_ROW_Y, SOL_CARD_W, SOL_CARD_H)
        self._draw_empty_slot(screen, waste_base)

        if game.waste:
            hidden_top = drag is not None and drag.source_kind == "waste"
            visible_waste = game.waste[:-1] if hidden_top else game.waste
            show_slice = visible_waste[-3:] if game.draw_count == 3 else visible_waste[-1:]
            for idx, card in enumerate(show_slice):
                wx = COL_X[1] + idx * 28
                wy = TOP_ROW_Y
                is_top = (idx == len(show_slice) - 1) and not hidden_top
                b_col = None
                if is_top:
                    ui.waste_top_rect = pygame.Rect(wx, wy, SOL_CARD_W, SOL_CARD_H)
                    if ui.selected and ui.selected.source_kind == "waste":
                        b_col = GOLD_BRIGHT
                    elif hint and hint.source_kind == "waste":
                        b_col = (110, 235, 255)
                self._draw_card_with_shadow(screen, card, wx, wy, border_color=b_col)

        if game.can_auto_complete() and not game.auto_completing:
            ac_btn = Button(
                rect=pygame.Rect(334, 118, 214, 54),
                label="自動完成 (Space)",
                action="auto_complete",
                color=(212, 158, 38),
                hover_color=(236, 182, 56),
                active=True,
                font_size=20,
            )
            ui.buttons.append(ac_btn)
            self.ui_kit.draw_button(screen, ac_btn, mouse_pos)

        # Foundations
        watermarks = [Suit.SPADE, Suit.HEART, Suit.DIAMOND, Suit.CLUB]
        for f_idx in range(4):
            fx, fy = self.foundation_pos(f_idx)
            f_rect = pygame.Rect(fx, fy, SOL_CARD_W, SOL_CARD_H)
            ui.foundation_rects.append(f_rect)

            pile = game.foundations[f_idx]
            hiding_top = drag is not None and drag.source_kind == "foundation" and drag.source_index == f_idx
            shown_pile = pile[:-1] if hiding_top else pile

            is_hint_dst = hint is not None and hint.dest_kind == "foundation" and hint.dest_index == f_idx
            is_valid_drop = (
                drag is not None
                and len(drag.cards) == 1
                and game.can_place_on_foundation(drag.cards[0], f_idx)
            )
            if shown_pile:
                b_col = (110, 235, 255) if (is_hint_dst or is_valid_drop) else None
                if ui.selected and ui.selected.source_kind == "foundation" and ui.selected.source_index == f_idx:
                    b_col = GOLD_BRIGHT
                self._draw_card_with_shadow(screen, shown_pile[-1], fx, fy, border_color=b_col)
            else:
                self._draw_empty_slot(
                    screen,
                    f_rect,
                    suit_watermark=watermarks[f_idx],
                    highlight=(is_hint_dst or is_valid_drop),
                )

        # Tableau columns
        back_surf = self.ui_kit.get_card_back_surface(SOL_CARD_W, SOL_CARD_H)
        for col_idx in range(7):
            cx = COL_X[col_idx]
            col = game.tableau[col_idx]
            ys = self.tableau_card_positions(game, col_idx)

            is_hint_dst = hint is not None and hint.dest_kind == "tableau" and hint.dest_index == col_idx
            is_valid_drop = (
                drag is not None
                and not (drag.source_kind == "tableau" and drag.source_index == col_idx)
                and game.can_place_on_tableau(drag.cards[0], col_idx)
            )

            base_rect = pygame.Rect(cx, TABLEAU_Y, SOL_CARD_W, SOL_CARD_H)
            if not col:
                self._draw_empty_slot(screen, base_rect, label="K", highlight=(is_hint_dst or is_valid_drop))
                ui.tableau_slot_rects.append(base_rect)
                continue

            drag_cut = (
                drag.card_index
                if (drag is not None and drag.source_kind == "tableau" and drag.source_index == col_idx)
                else len(col)
            )
            if drag_cut == 0:
                self._draw_empty_slot(screen, base_rect, label="K", highlight=is_hint_dst)
                ui.tableau_slot_rects.append(base_rect)
                continue

            last_visible_y = TABLEAU_Y
            for row_idx in range(drag_cut):
                sc = col[row_idx]
                cy = ys[row_idx]
                last_visible_y = cy
                if not sc.face_up:
                    screen.blit(back_surf, (cx, cy))
                else:
                    b_col = None
                    if (
                        ui.selected is not None
                        and ui.selected.source_kind == "tableau"
                        and ui.selected.source_index == col_idx
                        and row_idx >= ui.selected.card_index
                    ):
                        b_col = GOLD_BRIGHT
                    elif (
                        hint is not None
                        and hint.source_kind == "tableau"
                        and hint.source_index == col_idx
                        and row_idx == hint.card_index
                    ):
                        b_col = (110, 235, 255)
                    elif row_idx == drag_cut - 1 and (is_hint_dst or is_valid_drop):
                        b_col = (110, 235, 255)

                    self._draw_card_with_shadow(screen, sc.card, cx, cy, border_color=b_col)
                    ui.tableau_card_rects.append(
                        (col_idx, row_idx, pygame.Rect(cx, cy, SOL_CARD_W, SOL_CARD_H))
                    )

            ui.tableau_slot_rects.append(
                pygame.Rect(cx, TABLEAU_Y, SOL_CARD_W, (last_visible_y - TABLEAU_Y) + SOL_CARD_H)
            )

        for fc in ui.flying_cards:
            t = min(1.0, fc.elapsed / max(0.01, fc.duration))
            ease = 1.0 - (1.0 - t) ** 3
            x = int(fc.start_x + (fc.end_x - fc.start_x) * ease)
            y = int(fc.start_y + (fc.end_y - fc.start_y) * ease - math.sin(math.pi * t) * 20.0)
            self._draw_card_with_shadow(screen, fc.card, x, y, elevated=True)

        if drag is not None:
            dx = int(drag.mouse_x - drag.offset_x)
            dy = int(drag.mouse_y - drag.offset_y)
            for idx, card in enumerate(drag.cards):
                self._draw_card_with_shadow(
                    screen,
                    card,
                    dx,
                    dy + idx * 30,
                    border_color=GOLD_BRIGHT if idx == 0 else None,
                    elevated=True,
                )

        toast = ""
        toast_col = (130, 235, 255)
        if ui.status_timer > 0 and ui.status_msg:
            toast = ui.status_msg
            toast_col = GOLD_BRIGHT
        elif hint is not None:
            toast = f"ヒント: {hint.description}"

        if toast:
            txt = self.ui_kit.font(16, bold=True).render(toast, True, toast_col)
            pill = pygame.Rect(0, 0, txt.get_width() + 36, 34)
            pill.center = (self.width // 2, self.height - 32)
            s = pygame.Surface((pill.w, pill.h), pygame.SRCALPHA)
            pygame.draw.rect(s, (10, 24, 20, 220), s.get_rect(), border_radius=17)
            pygame.draw.rect(s, toast_col, s.get_rect(), width=1, border_radius=17)
            screen.blit(s, pill.topleft)
            screen.blit(txt, txt.get_rect(center=pill.center))

        if game.won:
            self._render_victory_overlay(screen, game, ui, mouse_pos)

    def _render_top_bar(
        self,
        screen: pygame.Surface,
        game: SolitaireGame,
        ui: SolitaireUIState,
        mouse_pos: tuple[int, int],
        muted: bool,
    ) -> None:
        bar = pygame.Surface((self.width, 50), pygame.SRCALPHA)
        bar.fill((8, 22, 16, 205))
        screen.blit(bar, (0, 0))
        pygame.draw.line(screen, (64, 110, 84), (0, 50), (self.width, 50), 1)

        title = self.ui_kit.font(19, bold=True).render("ソリティア", True, GOLD_BRIGHT)
        screen.blit(title, (22, 11))

        mins = int(game.elapsed_seconds) // 60
        secs = int(game.elapsed_seconds) % 60
        stats = self.ui_kit.font(15).render(
            f"スコア: {game.score}    手数: {game.moves}    時間: {mins:02d}:{secs:02d}",
            True,
            WHITE,
        )
        screen.blit(stats, (148, 15))

        mode_lbl = "3枚引き" if game.draw_count == 3 else "1枚引き"
        btns = [
            Button(
                rect=pygame.Rect(542, 9, 102, 32),
                label=f"方式: {mode_lbl}",
                action="sol_toggle_draw",
                color=(44, 82, 98),
                hover_color=(60, 106, 126),
                font_size=13,
            ),
            Button(
                rect=pygame.Rect(652, 9, 92, 32),
                label="ヒント (H)",
                action="sol_hint",
                color=(36, 96, 86),
                hover_color=(50, 124, 110),
                disabled=game.won,
                font_size=13,
            ),
            Button(
                rect=pygame.Rect(752, 9, 88, 32),
                label="戻す (Z)",
                action="sol_undo",
                color=(72, 74, 52),
                hover_color=(98, 100, 68),
                disabled=not game.can_undo(),
                font_size=13,
            ),
            Button(
                rect=pygame.Rect(848, 9, 100, 32),
                label="新規ゲーム",
                action="sol_new",
                color=(42, 106, 68),
                hover_color=(56, 134, 86),
                font_size=13,
            ),
            Button(
                rect=pygame.Rect(956, 9, 94, 32),
                label="? ルール",
                action="open_rules",
                color=(44, 86, 112),
                hover_color=(60, 112, 144),
                font_size=13,
            ),
            Button(
                rect=pygame.Rect(1058, 9, 82, 32),
                label="音: OFF" if muted else "音: ON",
                action="toggle_mute",
                color=(36, 72, 56),
                hover_color=(52, 96, 76),
                font_size=13,
            ),
            Button(
                rect=pygame.Rect(1148, 9, 110, 32),
                label="ゲーム選択",
                action="go_menu",
                color=(74, 52, 46),
                hover_color=(104, 72, 62),
                font_size=13,
            ),
        ]
        ui.buttons.extend(btns)
        for b in btns:
            self.ui_kit.draw_button(screen, b, mouse_pos)

    def _render_victory_overlay(
        self,
        screen: pygame.Surface,
        game: SolitaireGame,
        ui: SolitaireUIState,
        mouse_pos: tuple[int, int],
    ) -> None:
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 130))
        screen.blit(dim, (0, 0))

        for p in ui.confetti:
            pts = []
            for k in range(4):
                a = p.angle + k * (math.pi / 2)
                rx = p.size if k % 2 == 0 else p.size * 0.55
                pts.append((p.x + math.cos(a) * rx, p.y + math.sin(a) * rx))
            pygame.draw.polygon(screen, p.color, pts)

        pw, ph = 540, 320
        px = (self.width - pw) // 2
        py = (self.height - ph) // 2
        panel = pygame.Surface((pw, ph), pygame.SRCALPHA)
        pygame.draw.rect(panel, PANEL_BG, panel.get_rect(), border_radius=20)
        pygame.draw.rect(panel, GOLD, panel.get_rect(), width=2, border_radius=20)
        screen.blit(panel, (px, py))

        title = self.ui_kit.font(38, bold=True).render("クリアおめでとう！", True, GOLD_BRIGHT)
        screen.blit(title, title.get_rect(center=(self.width // 2, py + 62)))

        mins = int(game.elapsed_seconds) // 60
        secs = int(game.elapsed_seconds) % 60
        info = self.ui_kit.font(21).render(
            f"スコア: {game.score} pt   /   手数: {game.moves}   /   時間: {mins:02d}:{secs:02d}",
            True,
            WHITE,
        )
        screen.blit(info, info.get_rect(center=(self.width // 2, py + 136)))

        mode_str = "3枚引きモード" if game.draw_count == 3 else "1枚引きモード"
        sub = self.ui_kit.font(16).render(f"クロンダイク・ソリティア ({mode_str})", True, MUTED_TEXT)
        screen.blit(sub, sub.get_rect(center=(self.width // 2, py + 178)))

        again_btn = Button(
            rect=pygame.Rect(px + 48, py + 232, 210, 52),
            label="もう一度遊ぶ",
            action="sol_new",
            color=(212, 158, 38),
            hover_color=(236, 182, 56),
            active=True,
            font_size=20,
        )
        menu_btn = Button(
            rect=pygame.Rect(px + 282, py + 232, 210, 52),
            label="ゲーム選択へ",
            action="go_menu",
            color=(52, 82, 70),
            hover_color=(68, 108, 92),
            font_size=19,
        )
        ui.buttons.extend([again_btn, menu_btn])
        self.ui_kit.draw_button(screen, again_btn, mouse_pos)
        self.ui_kit.draw_button(screen, menu_btn, mouse_pos)
