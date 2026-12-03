"""Pygame casino table renderer for Blackjack (21) using shared core.ui.CardUI."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import pygame

from core.cards import Card
from core.ui import (
    GOLD,
    GOLD_BRIGHT,
    MUTED_TEXT,
    WHITE,
    Button,
    CardUI,
)
from games.blackjack.state import BJHand, BJPhase, BlackjackGame

BJ_CARD_W = 104
BJ_CARD_H = 146

CHIP_COLORS: dict[int, tuple[tuple[int, int, int], tuple[int, int, int]]] = {
    10: ((38, 108, 196), (72, 146, 232)),
    25: ((32, 142, 76), (56, 178, 104)),
    50: ((196, 48, 56), (228, 76, 84)),
    100: ((122, 54, 178), (156, 82, 212)),
    500: ((206, 152, 32), (236, 180, 56)),
}


@dataclass
class ChipButton:
    denom: int
    center: tuple[int, int]
    radius: int
    disabled: bool = False


@dataclass
class BJFlyingCard:
    card: Card
    face_down: bool
    start_x: float
    start_y: float
    end_x: float
    end_y: float
    elapsed: float = 0.0
    duration: float = 0.22


@dataclass
class BlackjackUIState:
    buttons: list[Button] = field(default_factory=list)
    chip_buttons: list[ChipButton] = field(default_factory=list)
    flying_cards: list[BJFlyingCard] = field(default_factory=list)
    toast_msg: str = ""
    toast_timer: float = 0.0


class BlackjackRenderer:
    """Draws the casino Blackjack table, hands, chips, and actions."""

    def __init__(self, ui_kit: CardUI) -> None:
        self.ui_kit = ui_kit
        self.width = ui_kit.width
        self.height = ui_kit.height

    def shoe_pos(self) -> tuple[float, float]:
        return (self.width - 135.0, 125.0)

    def hand_center(self, num_hands: int, hand_idx: int) -> tuple[int, int]:
        if num_hands <= 1:
            return (self.width // 2, 492)
        return (375 if hand_idx == 0 else self.width - 375, 492)

    def _draw_card_shadow(
        self,
        screen: pygame.Surface,
        card: Card | None,
        x: int,
        y: int,
        face_down: bool = False,
        border_col: tuple[int, int, int] | None = None,
    ) -> None:
        shadow = pygame.Surface((BJ_CARD_W, BJ_CARD_H), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 90), shadow.get_rect(), border_radius=10)
        screen.blit(shadow, (x + 4, y + 7))

        if face_down or card is None:
            surf = self.ui_kit.get_card_back_surface(BJ_CARD_W, BJ_CARD_H)
        else:
            surf = self.ui_kit.get_card_surface(card, BJ_CARD_W, BJ_CARD_H, highlight_two=False)
        screen.blit(surf, (x, y))
        if border_col is not None:
            pygame.draw.rect(
                screen,
                border_col,
                pygame.Rect(x, y, BJ_CARD_W, BJ_CARD_H),
                width=3,
                border_radius=10,
            )

    def _draw_casino_chip(
        self,
        screen: pygame.Surface,
        chip: ChipButton,
        mouse_pos: tuple[int, int],
    ) -> None:
        cx, cy = chip.center
        r = chip.radius
        hovered = (not chip.disabled) and (math.hypot(mouse_pos[0] - cx, mouse_pos[1] - cy) <= r)
        draw_y = cy - 4 if hovered else cy

        base_col, hover_col = CHIP_COLORS.get(chip.denom, ((90, 90, 90), (120, 120, 120)))
        fill = (68, 74, 72) if chip.disabled else (hover_col if hovered else base_col)

        if not chip.disabled:
            pygame.draw.circle(screen, (6, 20, 14), (cx, draw_y + 5), r)

        pygame.draw.circle(screen, fill, (cx, draw_y), r)

        stripe_col = (140, 146, 144) if chip.disabled else (246, 244, 236)
        for k in range(8):
            ang = k * (math.pi / 4)
            x1 = cx + math.cos(ang) * (r - 8)
            y1 = draw_y + math.sin(ang) * (r - 8)
            x2 = cx + math.cos(ang) * (r - 2)
            y2 = draw_y + math.sin(ang) * (r - 2)
            pygame.draw.line(screen, stripe_col, (x1, y1), (x2, y2), 5)

        pygame.draw.circle(screen, stripe_col, (cx, draw_y), r, width=2)
        inner_r = r - 11
        pygame.draw.circle(screen, (244, 240, 230) if not chip.disabled else (100, 108, 104), (cx, draw_y), inner_r)
        pygame.draw.circle(screen, fill, (cx, draw_y), inner_r, width=2)

        lbl_col = (150, 156, 154) if chip.disabled else fill
        lbl_size = 14 if chip.denom >= 100 else 17
        lbl = self.ui_kit.font(lbl_size, bold=True).render(f"${chip.denom}", True, lbl_col)
        screen.blit(lbl, lbl.get_rect(center=(cx, draw_y)))

    def render(
        self,
        screen: pygame.Surface,
        game: BlackjackGame,
        ui: BlackjackUIState,
        mouse_pos: tuple[int, int],
        muted: bool,
    ) -> None:
        ui.buttons.clear()
        ui.chip_buttons.clear()

        screen.blit(self.ui_kit.table_bg, (0, 0))

        if game.phase in (BJPhase.PLAYER_TURN, BJPhase.DEALER_TURN):
            rule_mark = self.ui_kit.font(15, bold=True).render(
                "BLACKJACK PAYS 3 TO 2    •    DEALER STANDS ON ALL 17s",
                True,
                (46, 124, 84),
            )
            screen.blit(rule_mark, rule_mark.get_rect(center=(self.width // 2, 344)))

        self._render_top_bar(screen, game, ui, mouse_pos, muted)
        self._render_shoe_stack(screen, game)
        self._render_dealer(screen, game)
        self._render_center_banner(screen, game)
        self._render_player_hands(screen, game)
        self._render_bottom_controls(screen, game, ui, mouse_pos)

        for fc in ui.flying_cards:
            t = min(1.0, fc.elapsed / max(0.01, fc.duration))
            ease = 1.0 - (1.0 - t) ** 3
            x = int(fc.start_x + (fc.end_x - fc.start_x) * ease)
            y = int(fc.start_y + (fc.end_y - fc.start_y) * ease - math.sin(math.pi * t) * 24.0)
            self._draw_card_shadow(screen, fc.card, x, y, face_down=fc.face_down)

        if ui.toast_timer > 0 and ui.toast_msg:
            txt = self.ui_kit.font(16, bold=True).render(ui.toast_msg, True, GOLD_BRIGHT)
            pill = pygame.Rect(0, 0, txt.get_width() + 34, 34)
            pill.center = (self.width // 2, 74)
            s = pygame.Surface((pill.w, pill.h), pygame.SRCALPHA)
            pygame.draw.rect(s, (10, 24, 20, 225), s.get_rect(), border_radius=17)
            pygame.draw.rect(s, GOLD, s.get_rect(), width=1, border_radius=17)
            screen.blit(s, pill.topleft)
            screen.blit(txt, txt.get_rect(center=pill.center))

    def _render_top_bar(
        self,
        screen: pygame.Surface,
        game: BlackjackGame,
        ui: BlackjackUIState,
        mouse_pos: tuple[int, int],
        muted: bool,
    ) -> None:
        bar = pygame.Surface((self.width, 50), pygame.SRCALPHA)
        bar.fill((8, 22, 16, 205))
        screen.blit(bar, (0, 0))
        pygame.draw.line(screen, (64, 110, 84), (0, 50), (self.width, 50), 1)

        title = self.ui_kit.font(19, bold=True).render("ブラックジャック", True, GOLD_BRIGHT)
        screen.blit(title, (22, 11))

        chip_rect = pygame.Rect(200, 8, 196, 34)
        pygame.draw.rect(screen, (24, 56, 40), chip_rect, border_radius=17)
        pygame.draw.rect(screen, GOLD, chip_rect, width=1, border_radius=17)
        chip_txt = self.ui_kit.font(17, bold=True).render(f"チップ: ${game.chips:,}", True, GOLD_BRIGHT)
        screen.blit(chip_txt, chip_txt.get_rect(center=chip_rect.center))

        rec = self.ui_kit.font(15).render(
            f"勝 {game.wins} / 負 {game.losses} / 分 {game.pushes}    連勝: {game.streak}    残り山札: {len(game.shoe)}",
            True,
            MUTED_TEXT,
        )
        screen.blit(rec, (416, 15))

        top_btns = [
            Button(
                rect=pygame.Rect(self.width - 354, 9, 98, 32),
                label="? ルール",
                action="open_rules",
                color=(44, 86, 112),
                hover_color=(60, 112, 144),
                font_size=14,
            ),
            Button(
                rect=pygame.Rect(self.width - 246, 9, 98, 32),
                label="音: OFF" if muted else "音: ON",
                action="toggle_mute",
                color=(36, 72, 56),
                hover_color=(52, 96, 76),
                font_size=14,
            ),
            Button(
                rect=pygame.Rect(self.width - 138, 9, 118, 32),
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

    def _render_shoe_stack(self, screen: pygame.Surface, game: BlackjackGame) -> None:
        sx, sy = int(self.shoe_pos()[0]), int(self.shoe_pos()[1])
        back = self.ui_kit.get_card_back_surface(72, 100)
        for i in range(4):
            screen.blit(back, (sx - i * 3, sy - i * 2))
        lbl = self.ui_kit.font(13).render(f"SHOE ({len(game.shoe)})", True, MUTED_TEXT)
        screen.blit(lbl, lbl.get_rect(center=(sx + 30, sy + 114)))

    def _render_dealer(self, screen: pygame.Surface, game: BlackjackGame) -> None:
        cx = self.width // 2
        d_lbl = self.ui_kit.font(15, bold=True).render("DEALER", True, MUTED_TEXT)
        screen.blit(d_lbl, d_lbl.get_rect(center=(cx, 78)))

        if not game.dealer_cards:
            return

        n = len(game.dealer_cards)
        spacing = 46
        total_w = (n - 1) * spacing + BJ_CARD_W
        start_x = cx - total_w // 2
        card_y = 104

        for i, card in enumerate(game.dealer_cards):
            face_down = (i == 1) and (not game.dealer_hole_revealed)
            self._draw_card_shadow(screen, card, start_x + i * spacing, card_y, face_down=face_down)

        total, is_soft = game.dealer_total()
        if not game.dealer_hole_revealed:
            score_str = f"合計: {total} + ?"
            col = WHITE
            bg = (22, 48, 38, 220)
        elif total > 21:
            score_str = f"BUST! ({total})"
            col = (255, 130, 130)
            bg = (96, 26, 30, 230)
        elif len(game.dealer_cards) == 2 and total == 21:
            score_str = "BLACKJACK! (21)"
            col = GOLD_BRIGHT
            bg = (68, 48, 16, 235)
        else:
            soft_tag = "ソフト " if is_soft else ""
            score_str = f"合計: {soft_tag}{total}"
            col = WHITE
            bg = (22, 48, 38, 220)

        txt = self.ui_kit.font(16, bold=True).render(score_str, True, col)
        pill = pygame.Rect(0, 0, txt.get_width() + 30, 30)
        pill.center = (cx, card_y + BJ_CARD_H + 22)
        s = pygame.Surface((pill.w, pill.h), pygame.SRCALPHA)
        pygame.draw.rect(s, bg, s.get_rect(), border_radius=15)
        pygame.draw.rect(s, col, s.get_rect(), width=1, border_radius=15)
        screen.blit(s, pill.topleft)
        screen.blit(txt, txt.get_rect(center=pill.center))

    def _render_center_banner(self, screen: pygame.Surface, game: BlackjackGame) -> None:
        cx, cy = self.width // 2, 344

        if game.phase == BJPhase.BETTING:
            circle_r = 66
            pygame.draw.circle(screen, (16, 62, 42), (cx, cy), circle_r)
            pygame.draw.circle(screen, GOLD if game.current_bet > 0 else (84, 140, 108), (cx, cy), circle_r, width=3)

            bet_lbl = self.ui_kit.font(14, bold=True).render("BET", True, MUTED_TEXT)
            screen.blit(bet_lbl, bet_lbl.get_rect(center=(cx, cy - 22)))
            bet_val = self.ui_kit.font(28, bold=True).render(
                f"${game.current_bet:,}",
                True,
                GOLD_BRIGHT if game.current_bet > 0 else MUTED_TEXT,
            )
            screen.blit(bet_val, bet_val.get_rect(center=(cx, cy + 12)))

            if game.chips + game.current_bet == 0:
                hint = "チップがなくなりました — 下のボタンから補充できます"
                h_col = (255, 160, 140)
            elif game.current_bet == 0:
                hint = "下のチップをクリックして賭け金を選び、「ディール」を押してください"
                h_col = GOLD_BRIGHT
            else:
                hint = "さらにチップを追加するか、「ディール (Enter)」でカード配布！"
                h_col = (140, 245, 180)
            hs = self.ui_kit.font(17, bold=True).render(hint, True, h_col)
            screen.blit(hs, hs.get_rect(center=(cx, cy + 106)))

        elif game.phase == BJPhase.SETTLED and game.banner_text:
            col = GOLD_BRIGHT
            if "ディーラーの勝ち" in game.banner_text:
                col = (255, 130, 130)
            elif "勝ち" in game.banner_text:
                col = (130, 248, 175)
            elif "引き分け" in game.banner_text:
                col = (130, 210, 255)

            txt = self.ui_kit.font(26, bold=True).render(game.banner_text, True, col)
            box = pygame.Rect(0, 0, txt.get_width() + 56, 48)
            box.center = (cx, cy)
            s = pygame.Surface((box.w, box.h), pygame.SRCALPHA)
            pygame.draw.rect(s, (10, 20, 18, 232), s.get_rect(), border_radius=24)
            pygame.draw.rect(s, col, s.get_rect(), width=2, border_radius=24)
            screen.blit(s, box.topleft)
            screen.blit(txt, txt.get_rect(center=box.center))

    def _render_player_hands(self, screen: pygame.Surface, game: BlackjackGame) -> None:
        num = len(game.player_hands)
        if num == 0:
            return

        for idx, hand in enumerate(game.player_hands):
            cx, cy = self.hand_center(num, idx)
            is_active = game.phase == BJPhase.PLAYER_TURN and idx == game.active_hand_index
            self._render_single_player_hand(screen, hand, cx, cy, is_active, is_split=(num > 1), idx=idx)

    def _render_single_player_hand(
        self,
        screen: pygame.Surface,
        hand: BJHand,
        cx: int,
        cy: int,
        is_active: bool,
        is_split: bool,
        idx: int,
    ) -> None:
        if is_active:
            glow = pygame.Rect(cx - 175, cy - 92, 350, 212)
            s = pygame.Surface((glow.w, glow.h), pygame.SRCALPHA)
            pygame.draw.rect(s, (238, 198, 92, 28), s.get_rect(), border_radius=18)
            pygame.draw.rect(s, (*GOLD_BRIGHT, 190), s.get_rect(), width=2, border_radius=18)
            screen.blit(s, glow.topleft)

        tag = f"HAND {idx + 1}  •  " if is_split else ""
        dbl = " (DOUBLE)" if hand.doubled else ""
        bet_s = self.ui_kit.font(15, bold=True).render(f"{tag}BET: ${hand.bet:,}{dbl}", True, GOLD_BRIGHT)
        screen.blit(bet_s, bet_s.get_rect(center=(cx, cy - 72)))

        n = len(hand.cards)
        spacing = 42 if n <= 5 else 32
        total_w = (n - 1) * spacing + BJ_CARD_W
        start_x = cx - total_w // 2
        card_y = cy - 54
        for i, card in enumerate(hand.cards):
            b_col = GOLD_BRIGHT if (is_active and i == n - 1) else None
            self._draw_card_shadow(screen, card, start_x + i * spacing, card_y, border_col=b_col)

        total, is_soft = hand.total, hand.is_soft
        if hand.is_bust:
            sc_text = f"BUST! ({total})"
            sc_col = (255, 130, 130)
            sc_bg = (96, 26, 30, 230)
        elif hand.is_natural_blackjack:
            sc_text = "BLACKJACK! (21)"
            sc_col = GOLD_BRIGHT
            sc_bg = (68, 48, 16, 235)
        else:
            soft = "ソフト " if is_soft else ""
            sc_text = f"合計: {soft}{total}"
            sc_col = GOLD_BRIGHT if total == 21 else WHITE
            sc_bg = (22, 48, 38, 225)

        txt = self.ui_kit.font(16, bold=True).render(sc_text, True, sc_col)
        pill = pygame.Rect(0, 0, txt.get_width() + 30, 30)
        pill.center = (cx, card_y + BJ_CARD_H + 22)
        ps = pygame.Surface((pill.w, pill.h), pygame.SRCALPHA)
        pygame.draw.rect(ps, sc_bg, ps.get_rect(), border_radius=15)
        pygame.draw.rect(ps, sc_col, ps.get_rect(), width=1, border_radius=15)
        screen.blit(ps, pill.topleft)
        screen.blit(txt, txt.get_rect(center=pill.center))

        if hand.outcome:
            outcome_map = {
                "blackjack": (f"BLACKJACK!  +${hand.net:,}", GOLD_BRIGHT, (74, 52, 14, 240)),
                "win": (f"WIN!  +${hand.net:,}", (130, 250, 175), (18, 72, 42, 240)),
                "push": ("PUSH  ±$0", (130, 210, 255), (22, 58, 92, 240)),
                "bust": (f"BUST  -${abs(hand.net):,}", (255, 130, 130), (96, 24, 28, 240)),
                "lose": (f"LOSE  -${abs(hand.net):,}", (255, 140, 140), (88, 28, 32, 240)),
            }
            label, col, bg = outcome_map[hand.outcome]
            ot = self.ui_kit.font(18, bold=True).render(label, True, col)
            op = pygame.Rect(0, 0, ot.get_width() + 34, 34)
            op.center = (cx, card_y + BJ_CARD_H // 2)
            osurf = pygame.Surface((op.w, op.h), pygame.SRCALPHA)
            pygame.draw.rect(osurf, bg, osurf.get_rect(), border_radius=17)
            pygame.draw.rect(osurf, col, osurf.get_rect(), width=2, border_radius=17)
            screen.blit(osurf, op.topleft)
            screen.blit(ot, ot.get_rect(center=op.center))

    def _render_bottom_controls(
        self,
        screen: pygame.Surface,
        game: BlackjackGame,
        ui: BlackjackUIState,
        mouse_pos: tuple[int, int],
    ) -> None:
        tray = pygame.Surface((self.width - 48, 114), pygame.SRCALPHA)
        pygame.draw.rect(tray, (10, 24, 18, 195), tray.get_rect(), border_radius=18)
        pygame.draw.rect(tray, (66, 114, 88, 180), tray.get_rect(), width=1, border_radius=18)
        screen.blit(tray, (24, 662))

        if game.phase == BJPhase.BETTING:
            if game.chips == 0 and game.current_bet == 0:
                refill_btn = Button(
                    rect=pygame.Rect(self.width // 2 - 155, 692, 310, 54),
                    label="チップ補充 (+$1,000)",
                    action="bj_refill",
                    color=(212, 158, 38),
                    hover_color=(236, 182, 56),
                    active=True,
                    font_size=21,
                )
                ui.buttons.append(refill_btn)
                self.ui_kit.draw_button(screen, refill_btn, mouse_pos)
                return

            chip_start_x = 122
            for i, denom in enumerate(game.CHIP_DENOMS):
                cb = ChipButton(
                    denom=denom,
                    center=(chip_start_x + i * 94, 719),
                    radius=36,
                    disabled=(game.chips < denom),
                )
                ui.chip_buttons.append(cb)
                self._draw_casino_chip(screen, cb, mouse_pos)

            btns = [
                Button(
                    rect=pygame.Rect(606, 693, 118, 52),
                    label="クリア",
                    action="bj_clear",
                    color=(76, 62, 56),
                    hover_color=(104, 84, 76),
                    disabled=(game.current_bet == 0),
                    font_size=17,
                ),
                Button(
                    rect=pygame.Rect(736, 693, 134, 52),
                    label="前回と同額",
                    action="bj_rebet",
                    color=(44, 82, 98),
                    hover_color=(60, 108, 128),
                    disabled=(game.chips + game.current_bet == 0),
                    font_size=16,
                ),
                Button(
                    rect=pygame.Rect(882, 693, 116, 52),
                    label="ALL IN",
                    action="bj_allin",
                    color=(148, 52, 62),
                    hover_color=(182, 68, 78),
                    disabled=(game.chips == 0),
                    font_size=17,
                ),
                Button(
                    rect=pygame.Rect(1012, 691, 214, 56),
                    label="ディール (Enter)",
                    action="bj_deal",
                    color=(38, 146, 82),
                    hover_color=(52, 176, 102),
                    disabled=(game.current_bet == 0),
                    active=(game.current_bet > 0),
                    font_size=20,
                ),
            ]
            ui.buttons.extend(btns)
            for b in btns:
                self.ui_kit.draw_button(screen, b, mouse_pos)

        elif game.phase == BJPhase.PLAYER_TURN:
            btns = [
                Button(
                    rect=pygame.Rect(216, 691, 198, 56),
                    label="ヒット (H)",
                    action="bj_hit",
                    color=(36, 142, 82),
                    hover_color=(50, 172, 102),
                    disabled=not game.can_hit(),
                    font_size=21,
                ),
                Button(
                    rect=pygame.Rect(434, 691, 198, 56),
                    label="スタンド (S)",
                    action="bj_stand",
                    color=(172, 64, 54),
                    hover_color=(204, 82, 70),
                    disabled=not game.can_stand(),
                    font_size=21,
                ),
                Button(
                    rect=pygame.Rect(652, 691, 198, 56),
                    label="ダブル (D)",
                    action="bj_double",
                    color=(44, 96, 168),
                    hover_color=(62, 122, 202),
                    disabled=not game.can_double(),
                    font_size=20,
                ),
                Button(
                    rect=pygame.Rect(870, 691, 198, 56),
                    label="スプリット (P)",
                    action="bj_split",
                    color=(122, 58, 168),
                    hover_color=(150, 78, 202),
                    disabled=not game.can_split(),
                    font_size=19,
                ),
            ]
            ui.buttons.extend(btns)
            for b in btns:
                self.ui_kit.draw_button(screen, b, mouse_pos)

        elif game.phase == BJPhase.DEALER_TURN:
            wait = self.ui_kit.font(20, bold=True).render("ディーラーがカードを引いています...", True, GOLD_BRIGHT)
            screen.blit(wait, wait.get_rect(center=(self.width // 2, 719)))

        elif game.phase == BJPhase.SETTLED:
            if game.chips == 0:
                btns = [
                    Button(
                        rect=pygame.Rect(self.width // 2 - 155, 691, 310, 56),
                        label="チップ補充して続ける (+$1,000)",
                        action="bj_refill_next",
                        color=(212, 158, 38),
                        hover_color=(236, 182, 56),
                        active=True,
                        font_size=19,
                    )
                ]
            else:
                next_amt = min(max(10, game.last_bet), game.chips)
                btns = [
                    Button(
                        rect=pygame.Rect(self.width // 2 - 280, 691, 290, 56),
                        label=f"${next_amt:,} で次の勝負 (Enter)",
                        action="bj_quick_next",
                        color=(212, 158, 38),
                        hover_color=(236, 182, 56),
                        active=True,
                        font_size=19,
                    ),
                    Button(
                        rect=pygame.Rect(self.width // 2 + 30, 691, 250, 56),
                        label="賭け金を変更する",
                        action="bj_change_bet",
                        color=(44, 86, 74),
                        hover_color=(60, 114, 98),
                        font_size=19,
                    ),
                ]
            ui.buttons.extend(btns)
            for b in btns:
                self.ui_kit.draw_button(screen, b, mouse_pos)
