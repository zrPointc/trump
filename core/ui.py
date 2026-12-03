"""Shared Pygame UI toolkit: colors, vector suit symbols, cached cards, table background, buttons."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import pygame

from core.cards import Card, Suit

BUNDLED_FONT_PATH = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "MPLUS1p-Regular.ttf"

SCREEN_W = 1280
SCREEN_H = 800

CARD_W = 92
CARD_H = 130
MINI_CARD_W = 46
MINI_CARD_H = 66

# Palette
FELT_DARK = (12, 54, 36)
FELT_MID = (20, 88, 57)
WOOD_BORDER = (56, 32, 18)
GOLD = (238, 198, 92)
GOLD_BRIGHT = (255, 224, 128)
CREAM = (248, 245, 236)
INK_BLACK = (28, 32, 42)
INK_RED = (205, 42, 52)
JOKER_PURPLE = (122, 48, 178)
WHITE = (246, 248, 250)
MUTED_TEXT = (182, 204, 192)
PANEL_BG = (14, 24, 22, 228)


@dataclass
class Button:
    rect: pygame.Rect
    label: str
    action: str
    color: tuple[int, int, int] = (46, 122, 82)
    hover_color: tuple[int, int, int] = (62, 152, 104)
    disabled: bool = False
    active: bool = False
    font_size: int = 20


def _find_jp_font_name() -> str | None:
    candidates = [
        "meiryo",
        "yugothicui",
        "yugothic",
        "msgothic",
        "msuigothic",
        "hiraginosans",
        "notosanscjkjp",
    ]
    for name in candidates:
        if pygame.font.match_font(name):
            return name
    return None


def draw_suit_symbol(
    surf: pygame.Surface,
    suit: Suit,
    cx: float,
    cy: float,
    radius: float,
    color: tuple[int, int, int] | None = None,
) -> None:
    """Draw a crisp vector suit symbol independent of system font glyph coverage."""
    r = max(3.0, radius)
    if color is None:
        if suit == Suit.JOKER:
            color = JOKER_PURPLE
        elif suit.is_red:
            color = INK_RED
        else:
            color = INK_BLACK

    if suit == Suit.DIAMOND:
        pts = [
            (cx, cy - r * 1.05),
            (cx + r * 0.78, cy),
            (cx, cy + r * 1.05),
            (cx - r * 0.78, cy),
        ]
        pygame.draw.polygon(surf, color, pts)
    elif suit == Suit.HEART:
        lobe_r = max(2, int(round(r * 0.49)))
        lx = int(round(cx - r * 0.42))
        rx = int(round(cx + r * 0.42))
        ly = int(round(cy - r * 0.28))
        pygame.draw.circle(surf, color, (lx, ly), lobe_r)
        pygame.draw.circle(surf, color, (rx, ly), lobe_r)
        pts = [
            (cx - r * 0.89, cy - r * 0.14),
            (cx + r * 0.89, cy - r * 0.14),
            (cx, cy + r * 0.96),
        ]
        pygame.draw.polygon(surf, color, pts)
    elif suit == Suit.SPADE:
        lobe_r = max(2, int(round(r * 0.44)))
        lx = int(round(cx - r * 0.40))
        rx = int(round(cx + r * 0.40))
        ly = int(round(cy + r * 0.16))
        pygame.draw.circle(surf, color, (lx, ly), lobe_r)
        pygame.draw.circle(surf, color, (rx, ly), lobe_r)
        pts = [
            (cx, cy - r * 1.0),
            (cx + r * 0.84, cy + r * 0.08),
            (cx - r * 0.84, cy + r * 0.08),
        ]
        pygame.draw.polygon(surf, color, pts)
        stem = [
            (cx, cy + r * 0.18),
            (cx + r * 0.36, cy + r * 0.95),
            (cx - r * 0.36, cy + r * 0.95),
        ]
        pygame.draw.polygon(surf, color, stem)
    elif suit == Suit.CLUB:
        lobe_r = max(2, int(round(r * 0.36)))
        pygame.draw.circle(surf, color, (int(round(cx)), int(round(cy - r * 0.48))), lobe_r)
        pygame.draw.circle(surf, color, (int(round(cx - r * 0.52)), int(round(cy + r * 0.12))), lobe_r)
        pygame.draw.circle(surf, color, (int(round(cx + r * 0.52)), int(round(cy + r * 0.12))), lobe_r)
        pygame.draw.circle(surf, color, (int(round(cx)), int(round(cy + r * 0.02))), max(2, int(round(r * 0.22))))
        stem = [
            (cx, cy + r * 0.14),
            (cx + r * 0.32, cy + r * 0.95),
            (cx - r * 0.32, cy + r * 0.95),
        ]
        pygame.draw.polygon(surf, color, stem)
    else:  # JOKER 5-point star
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * (math.pi / 5)
            rad = r * 1.02 if i % 2 == 0 else r * 0.44
            pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
        pygame.draw.polygon(surf, color, pts)


class CardUI:
    """Shared rendering resources: Japanese fonts, felt background, cached cards, and buttons."""

    def __init__(self, width: int = SCREEN_W, height: int = SCREEN_H) -> None:
        self.width = width
        self.height = height
        self._bundled_font: str | None = (
            str(BUNDLED_FONT_PATH) if BUNDLED_FONT_PATH.is_file() else None
        )
        self._font_name = None if self._bundled_font else _find_jp_font_name()
        self._fonts: dict[tuple[int, bool], pygame.font.Font] = {}
        self._card_cache: dict[tuple[Card, int, int, bool], pygame.Surface] = {}
        self._back_cache: dict[tuple[int, int], pygame.Surface] = {}
        self.table_bg = self._build_table_background()

    def font(self, size: int, bold: bool = False) -> pygame.font.Font:
        key = (size, bold)
        if key not in self._fonts:
            if self._bundled_font:
                f = pygame.font.Font(self._bundled_font, size)
                if bold:
                    f.set_bold(True)
                self._fonts[key] = f
            elif self._font_name:
                self._fonts[key] = pygame.font.SysFont(self._font_name, size, bold=bold)
            else:
                self._fonts[key] = pygame.font.SysFont(None, size, bold=bold)
        return self._fonts[key]

    def _build_table_background(self) -> pygame.Surface:
        surf = pygame.Surface((self.width, self.height))
        surf.fill(WOOD_BORDER)

        felt_rect = pygame.Rect(14, 14, self.width - 28, self.height - 28)
        felt_layer = pygame.Surface((felt_rect.w, felt_rect.h), pygame.SRCALPHA)
        felt_layer.fill(FELT_DARK)

        cx, cy = felt_rect.w // 2, felt_rect.h // 2 - 20
        steps = 22
        for i in range(steps):
            t = i / (steps - 1)
            rx = int((felt_rect.w * 0.54) * (1.0 - t * 0.85))
            ry = int((felt_rect.h * 0.54) * (1.0 - t * 0.85))
            r = int(FELT_DARK[0] + (FELT_MID[0] - FELT_DARK[0]) * t)
            g = int(FELT_DARK[1] + (FELT_MID[1] - FELT_DARK[1]) * t)
            b = int(FELT_DARK[2] + (FELT_MID[2] - FELT_DARK[2]) * t)
            pygame.draw.ellipse(felt_layer, (r, g, b), pygame.Rect(cx - rx, cy - ry, rx * 2, ry * 2))

        mask = pygame.Surface((felt_rect.w, felt_rect.h), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=24)
        felt_layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        surf.blit(felt_layer, felt_rect.topleft)

        tcx, tcy = self.width // 2, self.height // 2 - 20
        pygame.draw.ellipse(
            surf,
            (38, 120, 80),
            pygame.Rect(tcx - 260, tcy - 135, 520, 270),
            width=2,
        )
        pygame.draw.rect(surf, (132, 98, 48), felt_rect, width=3, border_radius=24)
        return surf

    def get_card_surface(
        self,
        card: Card,
        w: int = CARD_W,
        h: int = CARD_H,
        highlight_two: bool = False,
    ) -> pygame.Surface:
        key = (card, w, h, highlight_two)
        if key in self._card_cache:
            return self._card_cache[key]

        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        radius = max(6, w // 10)
        rect = pygame.Rect(0, 0, w, h)

        bg = (252, 248, 255) if card.is_joker else CREAM
        pygame.draw.rect(surf, bg, rect, border_radius=radius)
        border_col = JOKER_PURPLE if card.is_joker else (188, 184, 174)
        pygame.draw.rect(surf, border_col, rect, width=2, border_radius=radius)

        if card.is_joker:
            inner = rect.inflate(-10, -10)
            pygame.draw.rect(surf, (232, 214, 248), inner, width=2, border_radius=max(4, radius - 3))
            draw_suit_symbol(surf, Suit.JOKER, w * 0.5, h * 0.44, min(w, h) * 0.25, JOKER_PURPLE)
            draw_suit_symbol(surf, Suit.JOKER, w * 0.5, h * 0.44, min(w, h) * 0.13, GOLD)

            jk_font = self.font(max(12, int(w * 0.18)), bold=True)
            lbl = jk_font.render("JOKER", True, JOKER_PURPLE)
            surf.blit(lbl, lbl.get_rect(center=(w * 0.5, h * 0.76)))

            corner_f = self.font(max(9, int(w * 0.13)), bold=True)
            c_lbl = corner_f.render("Joker", True, JOKER_PURPLE)
            surf.blit(c_lbl, (6, 5))
        else:
            color = INK_RED if card.suit.is_red else INK_BLACK
            rank_font = self.font(max(14, int(w * 0.24)), bold=True)
            rank_surf = rank_font.render(card.label, True, color)
            surf.blit(rank_surf, (8, 4))
            draw_suit_symbol(
                surf,
                card.suit,
                8 + rank_surf.get_width() * 0.45,
                8 + rank_surf.get_height() + w * 0.08,
                w * 0.095,
                color,
            )

            small_font = self.font(max(12, int(w * 0.19)), bold=True)
            br_surf = small_font.render(card.label, True, color)
            surf.blit(br_surf, (w - br_surf.get_width() - 7, h - br_surf.get_height() - 4))

            if card.rank in (11, 12, 13):  # J, Q, K court accent
                inner = pygame.Rect(int(w * 0.2), int(h * 0.24), int(w * 0.6), int(h * 0.52))
                tint = (252, 232, 232) if card.suit.is_red else (232, 236, 244)
                pygame.draw.rect(surf, tint, inner, border_radius=6)
                pygame.draw.rect(surf, GOLD, inner, width=1, border_radius=6)
                draw_suit_symbol(surf, card.suit, w * 0.5, h * 0.56, w * 0.19, color)
                crown_y = int(h * 0.36)
                crown_pts = [
                    (w * 0.36, crown_y + 8),
                    (w * 0.38, crown_y - 4),
                    (w * 0.44, crown_y + 2),
                    (w * 0.50, crown_y - 7),
                    (w * 0.56, crown_y + 2),
                    (w * 0.62, crown_y - 4),
                    (w * 0.64, crown_y + 8),
                ]
                pygame.draw.polygon(surf, GOLD, crown_pts)
            else:
                draw_suit_symbol(surf, card.suit, w * 0.5, h * 0.53, w * 0.26, color)
                if highlight_two and card.rank == 15:
                    pygame.draw.circle(surf, GOLD, (w - 13, 13), 4)

        self._card_cache[key] = surf
        return surf

    def get_card_back_surface(self, w: int = MINI_CARD_W, h: int = MINI_CARD_H) -> pygame.Surface:
        key = (w, h)
        if key in self._back_cache:
            return self._back_cache[key]

        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        radius = max(4, w // 9)
        rect = pygame.Rect(0, 0, w, h)
        pygame.draw.rect(surf, CREAM, rect, border_radius=radius)
        inner = rect.inflate(-6, -6)
        pygame.draw.rect(surf, (30, 62, 128), inner, border_radius=max(3, radius - 2))
        pygame.draw.rect(surf, GOLD, inner, width=1, border_radius=max(3, radius - 2))

        cx, cy = w * 0.5, h * 0.5
        dr = min(w, h) * 0.22
        pygame.draw.polygon(
            surf,
            (62, 108, 186),
            [(cx, cy - dr), (cx + dr * 0.8, cy), (cx, cy + dr), (cx - dr * 0.8, cy)],
        )
        pygame.draw.rect(surf, (175, 175, 175), rect, width=1, border_radius=radius)
        self._back_cache[key] = surf
        return surf

    def draw_button(self, screen: pygame.Surface, btn: Button, mouse_pos: tuple[int, int]) -> None:
        hovered = (not btn.disabled) and btn.rect.collidepoint(mouse_pos)
        if btn.disabled:
            bg = (52, 66, 60)
            border = (78, 92, 86)
            fg = (130, 144, 138)
        elif btn.active:
            bg = (196, 148, 36) if not hovered else (220, 170, 48)
            border = GOLD_BRIGHT
            fg = (24, 20, 12)
        else:
            bg = btn.hover_color if hovered else btn.color
            border = GOLD if hovered else (130, 185, 155)
            fg = WHITE

        if not btn.disabled:
            shadow = btn.rect.move(0, 3)
            pygame.draw.rect(screen, (8, 22, 16), shadow, border_radius=10)

        pygame.draw.rect(screen, bg, btn.rect, border_radius=10)
        pygame.draw.rect(screen, border, btn.rect, width=2, border_radius=10)

        lbl = self.font(btn.font_size, bold=True).render(btn.label, True, fg)
        screen.blit(lbl, lbl.get_rect(center=btn.rect.center))
