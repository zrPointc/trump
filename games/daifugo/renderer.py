"""Daifugo-specific Pygame renderer using shared core.ui.CardUI."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import pygame

from core.cards import Card, Suit
from core.ui import (
    CARD_H,
    CARD_W,
    GOLD,
    GOLD_BRIGHT,
    MUTED_TEXT,
    PANEL_BG,
    WHITE,
    Button,
    CardUI,
    draw_suit_symbol,
)
from games.daifugo.rules import RulesConfig
from games.daifugo.state import DaifugoGame, Phase, Player, RankTitle

RANK_COLORS: dict[RankTitle, tuple[int, int, int]] = {
    RankTitle.DAIFUGO: (245, 198, 66),
    RankTitle.FUGO: (110, 210, 245),
    RankTitle.HINMIN: (195, 165, 220),
    RankTitle.DAIHINMIN: (220, 110, 110),
    RankTitle.NONE: (150, 170, 162),
}


@dataclass
class FlyingCard:
    card: Card
    start_x: float
    start_y: float
    end_x: float
    end_y: float
    elapsed: float = 0.0
    duration: float = 0.24


@dataclass
class FloatingBanner:
    text: str
    color: tuple[int, int, int]
    elapsed: float = 0.0
    duration: float = 1.65


@dataclass
class DaifugoUIState:
    selected_cards: list[Card] = field(default_factory=list)
    hovered_card: Card | None = None
    card_lift: dict[Card, float] = field(default_factory=dict)
    flying_cards: list[FlyingCard] = field(default_factory=list)
    banners: list[FloatingBanner] = field(default_factory=list)
    flash_error: str = ""
    flash_error_timer: float = 0.0
    human_card_rects: list[tuple[Card, pygame.Rect]] = field(default_factory=list)
    buttons: list[Button] = field(default_factory=list)


class DaifugoRenderer:
    """Renders all Daifugo screens (Rule setup, Playing, Exchange, Round Over)."""

    def __init__(self, ui_kit: CardUI) -> None:
        self.ui_kit = ui_kit
        self.width = ui_kit.width
        self.height = ui_kit.height

    def player_anchor(self, player_index: int) -> tuple[float, float]:
        return {
            0: (self.width * 0.5, 620.0),
            1: (130.0, 350.0),
            2: (self.width * 0.5, 110.0),
            3: (self.width - 130.0, 350.0),
        }.get(player_index, (self.width * 0.5, self.height * 0.5))

    def render(
        self,
        screen: pygame.Surface,
        game: DaifugoGame,
        ui: DaifugoUIState,
        mouse_pos: tuple[int, int],
        muted: bool,
    ) -> None:
        ui.buttons.clear()
        ui.human_card_rects.clear()

        screen.blit(self.ui_kit.table_bg, (0, 0))

        if game.phase in (Phase.PLAYING, Phase.EXCHANGE) and game.is_revolution:
            overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            pygame.draw.rect(overlay, (170, 28, 48, 45), overlay.get_rect())
            pygame.draw.rect(
                overlay,
                (235, 70, 88, 170),
                pygame.Rect(14, 14, self.width - 28, self.height - 28),
                width=4,
                border_radius=24,
            )
            screen.blit(overlay, (0, 0))

        if game.phase == Phase.TITLE:
            self._render_title_screen(screen, game, ui, mouse_pos, muted)
            return

        self._render_top_bar(screen, game, ui, mouse_pos, muted)
        self._render_cpu_top(screen, game, game.players[2])
        self._render_cpu_side(screen, game, game.players[1], is_left=True)
        self._render_cpu_side(screen, game, game.players[3], is_left=False)
        self._render_table_center(screen, game, ui)
        self._render_human_hand(screen, game, ui)
        self._render_bottom_bar(screen, game, ui, mouse_pos)

        for fc in ui.flying_cards:
            t = min(1.0, fc.elapsed / max(0.01, fc.duration))
            ease = 1.0 - (1.0 - t) ** 3
            x = fc.start_x + (fc.end_x - fc.start_x) * ease
            y = fc.start_y + (fc.end_y - fc.start_y) * ease - math.sin(math.pi * t) * 32.0
            surf = self.ui_kit.get_card_surface(fc.card, highlight_two=True)
            screen.blit(surf, (int(x - CARD_W / 2), int(y - CARD_H / 2)))

        if game.phase == Phase.EXCHANGE:
            self._render_exchange_overlay(screen, game, ui, mouse_pos)
        elif game.phase == Phase.ROUND_OVER:
            self._render_round_over_overlay(screen, game, ui, mouse_pos)

        self._render_banners(screen, ui)

    def _render_title_screen(
        self,
        screen: pygame.Surface,
        game: DaifugoGame,
        ui: DaifugoUIState,
        mouse_pos: tuple[int, int],
        muted: bool,
    ) -> None:
        demo_cards = [
            Card(Suit.SPADE, 3),
            Card(Suit.HEART, 8),
            Card(Suit.DIAMOND, 15),
            Card(Suit.JOKER, 16, 0),
        ]
        for idx, c in enumerate(demo_cards):
            surf = self.ui_kit.get_card_surface(c, highlight_two=True)
            angle = -18 + idx * 12
            rot = pygame.transform.rotozoom(surf, -angle, 1.05)
            cx = self.width // 2 - 140 + idx * 92
            cy = 118 + abs(idx - 1.5) * 14
            screen.blit(rot, rot.get_rect(center=(cx, cy)))

        panel = pygame.Surface((780, 560), pygame.SRCALPHA)
        pygame.draw.rect(panel, PANEL_BG, panel.get_rect(), border_radius=20)
        pygame.draw.rect(panel, GOLD, panel.get_rect(), width=2, border_radius=20)
        px = (self.width - 780) // 2
        py = 175
        screen.blit(panel, (px, py))

        title_surf = self.ui_kit.font(48, bold=True).render("大 富 豪", True, GOLD_BRIGHT)
        screen.blit(title_surf, title_surf.get_rect(center=(self.width // 2, py + 52)))

        sub = self.ui_kit.font(17).render("Pygame トランプ対戦 (あなた vs CPU 3人)", True, MUTED_TEXT)
        screen.blit(sub, sub.get_rect(center=(self.width // 2, py + 94)))

        sec_lbl = self.ui_kit.font(19, bold=True).render("ルール設定（クリックで切替）", True, WHITE)
        screen.blit(sec_lbl, (px + 42, py + 128))

        rules: RulesConfig = game.rules
        toggle_specs = [
            ("toggle_joker", f"ジョーカー: {rules.joker_count} 枚", rules.joker_count > 0),
            ("toggle_revolution", f"革命 (4枚出し): {'ON' if rules.revolution else 'OFF'}", rules.revolution),
            ("toggle_eight_giri", f"8切り: {'ON' if rules.eight_giri else 'OFF'}", rules.eight_giri),
            ("toggle_stairs", f"階段 (3枚〜): {'ON' if rules.stairs else 'OFF'}", rules.stairs),
            ("toggle_shibari", f"スート縛り: {'ON' if rules.shibari else 'OFF'}", rules.shibari),
            ("toggle_spade3", f"スペ3返し: {'ON' if rules.spade3_return else 'OFF'}", rules.spade3_return),
            ("toggle_miyako", f"都落ち: {'ON' if rules.miyako_ochi else 'OFF'}", rules.miyako_ochi),
            ("toggle_foul", f"反則上がり: {'ON' if rules.foul_finish else 'OFF'}", rules.foul_finish),
        ]

        col_w = 335
        row_h = 52
        for i, (action, label, is_on) in enumerate(toggle_specs):
            col = i % 2
            row = i // 2
            bx = px + 42 + col * (col_w + 26)
            by = py + 166 + row * (row_h + 12)
            btn = Button(
                rect=pygame.Rect(bx, by, col_w, row_h),
                label=label,
                action=action,
                color=(36, 98, 68) if is_on else (56, 62, 64),
                hover_color=(48, 124, 86) if is_on else (72, 80, 82),
                font_size=18,
            )
            ui.buttons.append(btn)
            self.ui_kit.draw_button(screen, btn, mouse_pos)

        start_btn = Button(
            rect=pygame.Rect(self.width // 2 - 150, py + 454, 300, 58),
            label="ゲームスタート",
            action="start_game",
            color=(212, 158, 38),
            hover_color=(236, 182, 56),
            active=True,
            font_size=24,
        )
        ui.buttons.append(start_btn)
        self.ui_kit.draw_button(screen, start_btn, mouse_pos)

        top_btns = [
            Button(
                rect=pygame.Rect(28, 24, 152, 36),
                label="← ゲーム選択",
                action="go_menu",
                color=(40, 74, 58),
                hover_color=(56, 98, 78),
                font_size=15,
            ),
            Button(
                rect=pygame.Rect(self.width - 266, 24, 116, 36),
                label="? ルール説明",
                action="open_rules",
                color=(44, 86, 112),
                hover_color=(60, 112, 144),
                font_size=14,
            ),
            Button(
                rect=pygame.Rect(self.width - 140, 24, 110, 36),
                label="音: OFF" if muted else "音: ON",
                action="toggle_mute",
                color=(40, 74, 58),
                hover_color=(56, 98, 78),
                font_size=15,
            ),
        ]
        ui.buttons.extend(top_btns)
        for b in top_btns:
            self.ui_kit.draw_button(screen, b, mouse_pos)

        tip = self.ui_kit.font(14).render("操作: カードをクリックで選択 / Enter: 出す / P: パス / 右クリック: 選択解除", True, MUTED_TEXT)
        screen.blit(tip, tip.get_rect(center=(self.width // 2, py + 534)))

    def _render_top_bar(
        self,
        screen: pygame.Surface,
        game: DaifugoGame,
        ui: DaifugoUIState,
        mouse_pos: tuple[int, int],
        muted: bool,
    ) -> None:
        bar = pygame.Surface((self.width, 48), pygame.SRCALPHA)
        bar.fill((8, 22, 16, 200))
        screen.blit(bar, (0, 0))
        pygame.draw.line(screen, (64, 110, 84), (0, 48), (self.width, 48), 1)

        round_txt = self.ui_kit.font(18, bold=True).render(f"第 {game.round_number} 戦", True, GOLD_BRIGHT)
        screen.blit(round_txt, (24, 11))

        pill_x = 128
        if game.is_revolution:
            rev_rect = pygame.Rect(pill_x, 8, 306, 32)
            pygame.draw.rect(screen, (175, 36, 52), rev_rect, border_radius=16)
            pygame.draw.rect(screen, (255, 130, 140), rev_rect, width=2, border_radius=16)
            r_txt = self.ui_kit.font(15, bold=True).render("革命中 (2 < A < ... < 3 < Joker)", True, WHITE)
            screen.blit(r_txt, r_txt.get_rect(center=rev_rect.center))
            pill_x += 318
        else:
            norm_txt = self.ui_kit.font(14).render("強さ順: 3 < 4 < ... < A < 2 < Joker", True, MUTED_TEXT)
            screen.blit(norm_txt, (pill_x, 14))
            pill_x += 268

        if game.locked_suits:
            lock_w = 104 + len(game.locked_suits) * 22
            lock_rect = pygame.Rect(pill_x, 8, lock_w, 32)
            pygame.draw.rect(screen, (28, 86, 146), lock_rect, border_radius=16)
            pygame.draw.rect(screen, (120, 204, 255), lock_rect, width=2, border_radius=16)
            l_txt = self.ui_kit.font(15, bold=True).render("縛り中:", True, WHITE)
            screen.blit(l_txt, (lock_rect.x + 14, lock_rect.y + 5))
            sx = lock_rect.x + 84
            for s in sorted(game.locked_suits):
                col = (255, 120, 128) if s.is_red else WHITE
                draw_suit_symbol(screen, s, sx, lock_rect.centery, 8.5, col)
                sx += 22

        top_btns = [
            Button(
                rect=pygame.Rect(self.width - 470, 8, 100, 32),
                label="? ルール",
                action="open_rules",
                color=(44, 86, 112),
                hover_color=(60, 112, 144),
                font_size=14,
            ),
            Button(
                rect=pygame.Rect(self.width - 360, 8, 92, 32),
                label="音: OFF" if muted else "音: ON",
                action="toggle_mute",
                color=(36, 72, 56),
                hover_color=(52, 96, 76),
                font_size=14,
            ),
            Button(
                rect=pygame.Rect(self.width - 258, 8, 114, 32),
                label="ルール設定",
                action="go_title",
                color=(54, 72, 86),
                hover_color=(72, 94, 112),
                font_size=14,
            ),
            Button(
                rect=pygame.Rect(self.width - 134, 8, 114, 32),
                label="ゲーム選択",
                action="go_menu",
                color=(74, 52, 46),
                hover_color=(104, 72, 62),
                font_size=14,
            ),
        ]
        ui.buttons.extend(top_btns)
        for b in top_btns:
            self.ui_kit.draw_button(screen, b, mouse_pos)

    def _draw_player_badge(
        self,
        screen: pygame.Surface,
        player: Player,
        rect: pygame.Rect,
        is_turn: bool,
    ) -> None:
        surf = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        bg = (22, 48, 36, 225) if not is_turn else (44, 76, 48, 240)
        pygame.draw.rect(surf, bg, surf.get_rect(), border_radius=12)
        border = GOLD_BRIGHT if is_turn else (90, 130, 110)
        pygame.draw.rect(surf, border, surf.get_rect(), width=3 if is_turn else 1, border_radius=12)
        screen.blit(surf, rect.topleft)

        name_col = GOLD_BRIGHT if is_turn else WHITE
        name_s = self.ui_kit.font(16, bold=True).render(player.name, True, name_col)
        screen.blit(name_s, (rect.x + 12, rect.y + 8))

        display_rank = player.new_rank if player.new_rank is not None else player.prev_rank
        if display_rank != RankTitle.NONE:
            rcol = RANK_COLORS[display_rank]
            r_s = self.ui_kit.font(13, bold=True).render(display_rank.label, True, rcol)
            screen.blit(r_s, (rect.right - r_s.get_width() - 10, rect.y + 10))

        if player.finished:
            status = player.last_action or "上がり"
            st_col = (255, 120, 120) if player.foul_finished else (130, 245, 170)
        elif player.passed:
            status = f"残り {len(player.hand)}枚  [PASS]"
            st_col = (220, 180, 120)
        else:
            turn_tag = "  ◀ あなたの番" if player.is_human else "  ◀ 思考中"
            status = f"残り {len(player.hand)}枚" + (turn_tag if is_turn else "")
            st_col = GOLD_BRIGHT if is_turn else MUTED_TEXT

        st_s = self.ui_kit.font(14).render(status, True, st_col)
        screen.blit(st_s, (rect.x + 12, rect.y + 34))

    def _render_cpu_top(self, screen: pygame.Surface, game: DaifugoGame, player: Player) -> None:
        is_turn = game.phase == Phase.PLAYING and game.current_turn == player.index
        badge = pygame.Rect(self.width // 2 - 115, 58, 230, 62)
        self._draw_player_badge(screen, player, badge, is_turn)

        n = len(player.hand)
        if n > 0:
            back = self.ui_kit.get_card_back_surface(38, 54)
            step = min(20, 260 // max(1, n))
            total_w = (n - 1) * step + 38
            start_x = self.width // 2 - total_w // 2
            for i in range(n):
                screen.blit(back, (start_x + i * step, 126))

    def _render_cpu_side(
        self,
        screen: pygame.Surface,
        game: DaifugoGame,
        player: Player,
        is_left: bool,
    ) -> None:
        is_turn = game.phase == Phase.PLAYING and game.current_turn == player.index
        bx = 24 if is_left else self.width - 224
        badge = pygame.Rect(bx, 186, 200, 62)
        self._draw_player_badge(screen, player, badge, is_turn)

        n = len(player.hand)
        if n > 0:
            back = self.ui_kit.get_card_back_surface(54, 38)
            step = min(16, 210 // max(1, n))
            cx = bx + 68 if is_left else bx + 78
            start_y = 260
            for i in range(n):
                screen.blit(back, (cx, start_y + i * step))

    def _render_table_center(
        self,
        screen: pygame.Surface,
        game: DaifugoGame,
        ui: DaifugoUIState,
    ) -> None:
        cx, cy = self.width // 2, 340

        if len(game.table_history) >= 2:
            prev_play = game.table_history[-2]
            self._draw_card_fan(screen, prev_play.cards, cx - 18, cy - 12, spacing=34, dim=True)

        if game.table_play is not None:
            self._draw_card_fan(screen, game.table_play.cards, cx, cy, spacing=44, dim=False)
            if game.last_player_index is not None:
                who = game.players[game.last_player_index].name
                info = self.ui_kit.font(15).render(
                    f"{who}: {game.table_play.description()}",
                    True,
                    MUTED_TEXT,
                )
                screen.blit(info, info.get_rect(center=(cx, cy + 92)))
        else:
            empty_s = self.ui_kit.font(20).render("場にカードはありません（親から自由にプレイ）", True, (118, 175, 142))
            screen.blit(empty_s, empty_s.get_rect(center=(cx, cy)))

        self._render_selection_hint(screen, game, ui)

    def _draw_card_fan(
        self,
        screen: pygame.Surface,
        cards: tuple[Card, ...],
        cx: int,
        cy: int,
        spacing: int = 44,
        dim: bool = False,
    ) -> None:
        n = len(cards)
        total_w = (n - 1) * spacing + CARD_W
        start_x = cx - total_w // 2
        for i, card in enumerate(cards):
            x = start_x + i * spacing
            y = cy - CARD_H // 2
            shadow = pygame.Surface((CARD_W, CARD_H), pygame.SRCALPHA)
            pygame.draw.rect(shadow, (0, 0, 0, 80), shadow.get_rect(), border_radius=9)
            screen.blit(shadow, (x + 4, y + 6))

            surf = self.ui_kit.get_card_surface(card, highlight_two=True)
            if dim:
                faded = surf.copy()
                faded.set_alpha(120)
                screen.blit(faded, (x, y))
            else:
                screen.blit(surf, (x, y))

    def _render_selection_hint(
        self,
        screen: pygame.Surface,
        game: DaifugoGame,
        ui: DaifugoUIState,
    ) -> None:
        msg = ""
        col = MUTED_TEXT
        bg = (12, 34, 24, 195)

        if ui.flash_error_timer > 0 and ui.flash_error:
            msg = ui.flash_error
            col = (255, 145, 145)
            bg = (80, 22, 26, 225)
        elif game.phase == Phase.PLAYING:
            if game.current_turn == 0:
                if ui.selected_cards:
                    play, desc, would_foul, foul_reason = game.preview_human_selection(ui.selected_cards)
                    if play is not None:
                        if would_foul:
                            msg = f"⚠ 反則上がりになります ({foul_reason})"
                            col = (255, 128, 128)
                            bg = (96, 26, 28, 230)
                        else:
                            msg = f"出せます: {desc}"
                            col = (140, 250, 175)
                            bg = (18, 64, 40, 220)
                    else:
                        msg = desc
                        col = (255, 196, 132)
                        bg = (58, 38, 18, 215)
                else:
                    msg = "あなたの番です — 出すカードを選んでください"
                    col = GOLD_BRIGHT
                    bg = (24, 54, 38, 210)
            else:
                cur = game.players[game.current_turn]
                msg = f"{cur.name} が考えています..."
                col = MUTED_TEXT

        if msg:
            txt = self.ui_kit.font(16, bold=True).render(msg, True, col)
            pill = pygame.Rect(0, 0, txt.get_width() + 36, 34)
            pill.center = (self.width // 2, 504)
            s = pygame.Surface((pill.w, pill.h), pygame.SRCALPHA)
            pygame.draw.rect(s, bg, s.get_rect(), border_radius=17)
            pygame.draw.rect(s, col, s.get_rect(), width=1, border_radius=17)
            screen.blit(s, pill.topleft)
            screen.blit(txt, txt.get_rect(center=pill.center))

    def _render_human_hand(
        self,
        screen: pygame.Surface,
        game: DaifugoGame,
        ui: DaifugoUIState,
    ) -> None:
        hand = game.players[0].hand
        n = len(hand)
        if n == 0:
            return

        max_span = 960
        step = min(66, (max_span - CARD_W) // max(1, n - 1)) if n > 1 else 0
        total_w = (n - 1) * step + CARD_W
        start_x = (self.width - total_w) // 2
        base_y = 562

        selected_set = set(ui.selected_cards)

        for i, card in enumerate(hand):
            lift = ui.card_lift.get(card, 0.0)
            x = start_x + i * step
            y = int(base_y - lift)
            rect = pygame.Rect(x, y, CARD_W, CARD_H)
            ui.human_card_rects.append((card, rect))

            shadow = pygame.Surface((CARD_W, CARD_H), pygame.SRCALPHA)
            pygame.draw.rect(shadow, (0, 0, 0, 95), shadow.get_rect(), border_radius=9)
            screen.blit(shadow, (x + 4, y + 6))

            screen.blit(self.ui_kit.get_card_surface(card, highlight_two=True), (x, y))

            if card in selected_set:
                pygame.draw.rect(screen, GOLD_BRIGHT, rect, width=3, border_radius=9)
            elif card == ui.hovered_card:
                pygame.draw.rect(screen, (150, 235, 195), rect, width=2, border_radius=9)

    def _render_bottom_bar(
        self,
        screen: pygame.Surface,
        game: DaifugoGame,
        ui: DaifugoUIState,
        mouse_pos: tuple[int, int],
    ) -> None:
        human = game.players[0]
        is_turn = game.phase == Phase.PLAYING and game.current_turn == 0

        badge = pygame.Rect(24, 712, 260, 62)
        self._draw_player_badge(screen, human, badge, is_turn)

        pts_s = self.ui_kit.font(13).render(f"通算スコア: {human.total_points} pt", True, MUTED_TEXT)
        screen.blit(pts_s, (296, 734))

        can_play = False
        if is_turn and ui.selected_cards:
            play, _, _, _ = game.preview_human_selection(ui.selected_cards)
            can_play = play is not None

        play_btn = Button(
            rect=pygame.Rect(480, 716, 176, 52),
            label="出す (Enter)",
            action="play",
            color=(38, 146, 82),
            hover_color=(52, 176, 102),
            disabled=not can_play,
            active=can_play,
            font_size=20,
        )
        pass_btn = Button(
            rect=pygame.Rect(672, 716, 142, 52),
            label="パス (P)",
            action="pass",
            color=(148, 72, 52),
            hover_color=(178, 88, 64),
            disabled=not game.can_pass(0),
            font_size=19,
        )
        clear_btn = Button(
            rect=pygame.Rect(830, 716, 134, 52),
            label="選択解除",
            action="clear_sel",
            color=(52, 78, 72),
            hover_color=(72, 104, 96),
            disabled=len(ui.selected_cards) == 0,
            font_size=17,
        )
        sort_lbl = "並び: スート順" if game.sort_by_suit else "並び: 強さ順"
        sort_btn = Button(
            rect=pygame.Rect(980, 716, 168, 52),
            label=sort_lbl,
            action="toggle_sort",
            color=(44, 76, 98),
            hover_color=(60, 98, 124),
            font_size=16,
        )

        if game.phase == Phase.PLAYING:
            ui.buttons.extend([play_btn, pass_btn, clear_btn, sort_btn])
            for b in (play_btn, pass_btn, clear_btn, sort_btn):
                self.ui_kit.draw_button(screen, b, mouse_pos)
        elif game.phase == Phase.EXCHANGE:
            ui.buttons.extend([clear_btn, sort_btn])
            self.ui_kit.draw_button(screen, clear_btn, mouse_pos)
            self.ui_kit.draw_button(screen, sort_btn, mouse_pos)

    def _render_exchange_overlay(
        self,
        screen: pygame.Surface,
        game: DaifugoGame,
        ui: DaifugoUIState,
        mouse_pos: tuple[int, int],
    ) -> None:
        summary = game.exchange_summary
        if summary is None:
            return

        pw, ph = 700, 330
        px = (self.width - pw) // 2
        py = 148
        panel = pygame.Surface((pw, ph), pygame.SRCALPHA)
        pygame.draw.rect(panel, PANEL_BG, panel.get_rect(), border_radius=18)
        pygame.draw.rect(panel, GOLD, panel.get_rect(), width=2, border_radius=18)
        screen.blit(panel, (px, py))

        title = self.ui_kit.font(26, bold=True).render(
            f"カード交換 — あなたは「{summary.human_role.label}」",
            True,
            GOLD_BRIGHT,
        )
        screen.blit(title, title.get_rect(center=(self.width // 2, py + 36)))

        if summary.waiting_for_human:
            desc = self.ui_kit.font(17).render(
                f"{summary.received_from_name} から最強札を受け取りました！ 下の手札から不要な {summary.need_to_give} 枚を選んでください。",
                True,
                WHITE,
            )
            screen.blit(desc, desc.get_rect(center=(self.width // 2, py + 76)))
            self._draw_card_fan(screen, tuple(summary.received_cards), self.width // 2, py + 168, spacing=98)

            ready = len(ui.selected_cards) == summary.need_to_give
            btn = Button(
                rect=pygame.Rect(self.width // 2 - 140, py + 258, 280, 50),
                label=f"選んだ {summary.need_to_give} 枚を渡す ({len(ui.selected_cards)}/{summary.need_to_give})",
                action="confirm_exchange",
                color=(42, 138, 82),
                hover_color=(56, 168, 102),
                disabled=not ready,
                active=ready,
                font_size=18,
            )
            ui.buttons.append(btn)
            self.ui_kit.draw_button(screen, btn, mouse_pos)
        else:
            desc = self.ui_kit.font(17).render(
                f"{summary.auto_gave_to_name} へ最強札を渡し、お返しのカードを受け取りました。",
                True,
                WHITE,
            )
            screen.blit(desc, desc.get_rect(center=(self.width // 2, py + 74)))

            l_lbl = self.ui_kit.font(15, bold=True).render("渡したカード", True, (255, 160, 160))
            r_lbl = self.ui_kit.font(15, bold=True).render("受け取ったカード", True, (140, 245, 180))
            screen.blit(l_lbl, l_lbl.get_rect(center=(px + 185, py + 106)))
            screen.blit(r_lbl, r_lbl.get_rect(center=(px + 515, py + 106)))

            self._draw_card_fan(screen, tuple(summary.auto_gave_cards), px + 185, py + 182, spacing=72)
            self._draw_card_fan(screen, tuple(summary.received_cards), px + 515, py + 182, spacing=72)

            btn = Button(
                rect=pygame.Rect(self.width // 2 - 125, py + 262, 250, 48),
                label="OK（ゲーム開始）",
                action="confirm_exchange",
                color=(42, 138, 82),
                hover_color=(56, 168, 102),
                active=True,
                font_size=19,
            )
            ui.buttons.append(btn)
            self.ui_kit.draw_button(screen, btn, mouse_pos)

    def _render_round_over_overlay(
        self,
        screen: pygame.Surface,
        game: DaifugoGame,
        ui: DaifugoUIState,
        mouse_pos: tuple[int, int],
    ) -> None:
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 145))
        screen.blit(dim, (0, 0))

        pw, ph = 640, 460
        px = (self.width - pw) // 2
        py = (self.height - ph) // 2
        panel = pygame.Surface((pw, ph), pygame.SRCALPHA)
        pygame.draw.rect(panel, PANEL_BG, panel.get_rect(), border_radius=20)
        pygame.draw.rect(panel, GOLD, panel.get_rect(), width=2, border_radius=20)
        screen.blit(panel, (px, py))

        title = self.ui_kit.font(32, bold=True).render(f"第 {game.round_number} 戦 結果発表", True, GOLD_BRIGHT)
        screen.blit(title, title.get_rect(center=(self.width // 2, py + 46)))

        ordered = sorted(
            game.players,
            key=lambda p: int(p.new_rank) if p.new_rank is not None else 99,
        )

        row_y = py + 102
        for p in ordered:
            rank = p.new_rank if p.new_rank is not None else RankTitle.DAIHINMIN
            row_rect = pygame.Rect(px + 42, row_y, pw - 84, 58)
            row_bg = (36, 72, 54) if p.is_human else (24, 42, 36)
            pygame.draw.rect(screen, row_bg, row_rect, border_radius=12)
            if p.is_human:
                pygame.draw.rect(screen, GOLD, row_rect, width=2, border_radius=12)

            r_col = RANK_COLORS[rank]
            r_s = self.ui_kit.font(22, bold=True).render(rank.label, True, r_col)
            n_s = self.ui_kit.font(20, bold=True).render(p.name, True, WHITE)
            note = " (反則)" if p.foul_finished else (" (都落ち)" if "都落ち" in p.last_action else "")
            note_s = self.ui_kit.font(15).render(note, True, (255, 130, 130))
            pts_s = self.ui_kit.font(18, bold=True).render(
                f"+{rank.points}pt  (計 {p.total_points}pt)",
                True,
                GOLD_BRIGHT,
            )

            screen.blit(r_s, (row_rect.x + 20, row_rect.y + 14))
            screen.blit(n_s, (row_rect.x + 140, row_rect.y + 16))
            screen.blit(note_s, (row_rect.x + 140 + n_s.get_width() + 6, row_rect.y + 20))
            screen.blit(pts_s, (row_rect.right - pts_s.get_width() - 20, row_rect.y + 17))
            row_y += 70

        next_btn = Button(
            rect=pygame.Rect(px + 60, py + ph - 78, 290, 52),
            label="次のゲームへ（カード交換）",
            action="next_round",
            color=(212, 158, 38),
            hover_color=(236, 182, 56),
            active=True,
            font_size=19,
        )
        title_btn = Button(
            rect=pygame.Rect(px + 370, py + ph - 78, 210, 52),
            label="ルール設定へ",
            action="go_title",
            color=(68, 60, 56),
            hover_color=(96, 84, 78),
            font_size=18,
        )
        ui.buttons.extend([next_btn, title_btn])
        self.ui_kit.draw_button(screen, next_btn, mouse_pos)
        self.ui_kit.draw_button(screen, title_btn, mouse_pos)

    def _render_banners(self, screen: pygame.Surface, ui: DaifugoUIState) -> None:
        base_y = 210
        for idx, b in enumerate(ui.banners[-3:]):
            t = b.elapsed / max(0.01, b.duration)
            if t < 0.12:
                alpha = int(255 * (t / 0.12))
            elif t > 0.75:
                alpha = int(255 * max(0.0, (1.0 - t) / 0.25))
            else:
                alpha = 255
            drift_y = int(base_y - idx * 54 - t * 22)

            txt = self.ui_kit.font(26, bold=True).render(b.text, True, b.color)
            pad_x, pad_y = 28, 10
            box = pygame.Surface((txt.get_width() + pad_x * 2, txt.get_height() + pad_y * 2), pygame.SRCALPHA)
            pygame.draw.rect(box, (10, 18, 16, int(alpha * 0.88)), box.get_rect(), border_radius=16)
            pygame.draw.rect(box, (*b.color, alpha), box.get_rect(), width=2, border_radius=16)
            txt_copy = txt.copy()
            txt_copy.set_alpha(alpha)
            box.blit(txt_copy, (pad_x, pad_y))
            screen.blit(box, box.get_rect(center=(self.width // 2, drift_y)))
