"""Game Selection Hub scene (Daifugo, Solitaire, Blackjack)."""

from __future__ import annotations

import sys

import pygame

from core.cards import Card, Suit
from core.scene import AppNavigator, Scene
from core.ui import (
    GOLD_BRIGHT,
    MUTED_TEXT,
    PANEL_BG,
    WHITE,
    Button,
    CardUI,
)

GAME_CARDS = [
    {
        "key": "daifugo",
        "rect": pygame.Rect(59, 206, 366, 478),
        "title": "大 富 豪",
        "badge": "4人対戦 / CPU 3人",
        "badge_col": (245, 198, 66),
        "desc_lines": [
            "革命・8切り・階段・縛り対応",
            "スペ3返し・都落ち・カード交換",
            "ルールは自由に ON/OFF 可能",
        ],
        "demo_cards": [
            Card(Suit.SPADE, 3),
            Card(Suit.HEART, 8),
            Card(Suit.DIAMOND, 15),
            Card(Suit.JOKER, 16, 0),
        ],
        "highlight_two": True,
    },
    {
        "key": "solitaire",
        "rect": pygame.Rect(457, 206, 366, 478),
        "title": "ソリティア",
        "badge": "1人用 / クロンダイク",
        "badge_col": (110, 220, 250),
        "desc_lines": [
            "ドラッグ＆クリック移動に対応",
            "1枚 / 3枚引き・無制限 Undo",
            "ヒント表示・ダブルクリック・自動完成",
        ],
        "demo_cards": [
            Card(Suit.SPADE, 14),
            Card(Suit.HEART, 13),
            Card(Suit.CLUB, 12),
            Card(Suit.DIAMOND, 11),
        ],
        "highlight_two": False,
    },
    {
        "key": "blackjack",
        "rect": pygame.Rect(855, 206, 366, 478),
        "title": "ブラックジャック",
        "badge": "ディーラー対戦 / 21",
        "badge_col": (255, 125, 135),
        "desc_lines": [
            "合計を 21 に近づけて勝負！",
            "チップ賭け・6デッキシュー",
            "ダブルダウン・スプリット対応",
        ],
        "demo_cards": [
            Card(Suit.SPADE, 14),
            Card(Suit.HEART, 13),
            Card(Suit.DIAMOND, 11),
        ],
        "highlight_two": False,
    },
]


class GameMenuRenderer:
    """Draws the 3-game selection hub."""

    def __init__(self, ui_kit: CardUI) -> None:
        self.ui_kit = ui_kit
        self.width = ui_kit.width
        self.height = ui_kit.height

    def render(
        self,
        screen: pygame.Surface,
        buttons: list[Button],
        mouse_pos: tuple[int, int],
        muted: bool,
    ) -> None:
        buttons.clear()
        screen.blit(self.ui_kit.table_bg, (0, 0))

        if sys.platform == "emscripten":
            top_btns = [
                Button(
                    rect=pygame.Rect(self.width - 140, 24, 110, 36),
                    label="音: OFF" if muted else "音: ON",
                    action="toggle_mute",
                    color=(40, 74, 58),
                    hover_color=(56, 98, 78),
                    font_size=15,
                ),
            ]
        else:
            top_btns = [
                Button(
                    rect=pygame.Rect(self.width - 266, 24, 104, 36),
                    label="音: OFF" if muted else "音: ON",
                    action="toggle_mute",
                    color=(40, 74, 58),
                    hover_color=(56, 98, 78),
                    font_size=15,
                ),
                Button(
                    rect=pygame.Rect(self.width - 152, 24, 122, 36),
                    label="ゲーム終了",
                    action="quit_app",
                    color=(122, 48, 48),
                    hover_color=(158, 62, 62),
                    font_size=15,
                ),
            ]
        buttons.extend(top_btns)
        for b in top_btns:
            self.ui_kit.draw_button(screen, b, mouse_pos)

        title = self.ui_kit.font(46, bold=True).render("トランプゲーム コレクション", True, GOLD_BRIGHT)
        screen.blit(title, title.get_rect(center=(self.width // 2, 100)))
        sub = self.ui_kit.font(18).render("遊びたいゲームを選んでください", True, MUTED_TEXT)
        screen.blit(sub, sub.get_rect(center=(self.width // 2, 148)))

        for spec in GAME_CARDS:
            key: str = spec["key"]
            rect: pygame.Rect = spec["rect"]
            hovered = rect.collidepoint(mouse_pos)
            draw_rect = rect.move(0, -6) if hovered else rect

            shadow = pygame.Surface((draw_rect.w, draw_rect.h), pygame.SRCALPHA)
            pygame.draw.rect(shadow, (0, 0, 0, 115), shadow.get_rect(), border_radius=22)
            screen.blit(shadow, (draw_rect.x + 6, draw_rect.y + 10))

            panel = pygame.Surface((draw_rect.w, draw_rect.h), pygame.SRCALPHA)
            bg = (20, 40, 34, 238) if hovered else PANEL_BG
            pygame.draw.rect(panel, bg, panel.get_rect(), border_radius=22)
            border_col = GOLD_BRIGHT if hovered else (112, 152, 128)
            pygame.draw.rect(panel, border_col, panel.get_rect(), width=3 if hovered else 2, border_radius=22)
            screen.blit(panel, draw_rect.topleft)

            b_col = spec["badge_col"]
            b_txt = self.ui_kit.font(14, bold=True).render(spec["badge"], True, (18, 22, 20))
            b_rect = pygame.Rect(0, 0, b_txt.get_width() + 26, 28)
            b_rect.center = (draw_rect.centerx, draw_rect.y + 36)
            pygame.draw.rect(screen, b_col, b_rect, border_radius=14)
            screen.blit(b_txt, b_txt.get_rect(center=b_rect.center))

            demo_cards: list[Card] = spec["demo_cards"]
            n_demo = len(demo_cards)
            fan_step = 54 if n_demo >= 4 else 62
            start_cx = draw_rect.centerx - ((n_demo - 1) * fan_step) // 2
            for i, c in enumerate(demo_cards):
                surf = self.ui_kit.get_card_surface(c, 78, 110, highlight_two=spec["highlight_two"])
                ang = (i - (n_demo - 1) / 2.0) * 11.0
                rot = pygame.transform.rotozoom(surf, -ang, 1.0)
                cx = start_cx + i * fan_step
                cy = draw_rect.y + 148 + abs(i - (n_demo - 1) / 2.0) * 9
                screen.blit(rot, rot.get_rect(center=(cx, cy)))

            t_s = self.ui_kit.font(30, bold=True).render(spec["title"], True, WHITE)
            screen.blit(t_s, t_s.get_rect(center=(draw_rect.centerx, draw_rect.y + 256)))

            dy = draw_rect.y + 298
            for line in spec["desc_lines"]:
                ls = self.ui_kit.font(15).render(line, True, MUTED_TEXT)
                screen.blit(ls, ls.get_rect(center=(draw_rect.centerx, dy)))
                dy += 28

            play_btn = Button(
                rect=pygame.Rect(draw_rect.x + 24, draw_rect.bottom - 72, 198, 48),
                label="このゲームで遊ぶ",
                action=f"select_{key}",
                color=(212, 158, 38) if hovered else (40, 118, 76),
                hover_color=(236, 182, 56),
                active=hovered,
                font_size=17,
            )
            card_rules_btn = Button(
                rect=pygame.Rect(draw_rect.right - 134, draw_rect.bottom - 72, 110, 48),
                label="? ルール",
                action=f"rules_{key}",
                color=(44, 86, 112),
                hover_color=(62, 116, 150),
                font_size=15,
            )
            self.ui_kit.draw_button(screen, play_btn, mouse_pos)
            self.ui_kit.draw_button(screen, card_rules_btn, mouse_pos)
            # Register rules button before full card hit rect so clicking it opens rules
            buttons.append(card_rules_btn)
            buttons.append(Button(rect=draw_rect, label="", action=f"select_{key}"))

        footer = self.ui_kit.font(14).render("どのゲームからでも上部ボタンでいつでもゲーム選択へ戻れます", True, MUTED_TEXT)
        screen.blit(footer, footer.get_rect(center=(self.width // 2, self.height - 46)))

        credit = self.ui_kit.font(11).render("Font: M PLUS 1p (SIL OFL 1.1)", True, (118, 152, 134))
        screen.blit(credit, (self.width - credit.get_width() - 28, self.height - 32))


class MenuScene(Scene):
    rules_tab = "daifugo"
    show_rules_tabs = True

    def __init__(self, nav: AppNavigator) -> None:
        super().__init__(nav)
        self.renderer = GameMenuRenderer(nav.ui_kit)
        self.buttons: list[Button] = []

    def render(self, screen: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        self.renderer.render(screen, self.buttons, mouse_pos, self.nav.sound.muted)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        for btn in self.buttons:
            if not btn.disabled and btn.rect.collidepoint(event.pos):
                if btn.action == "toggle_mute":
                    self.nav.sound.toggle_mute()
                elif btn.action == "quit_app":
                    self.nav.quit_app()
                elif btn.action.startswith("rules_"):
                    tab = btn.action.removeprefix("rules_")
                    self.nav.open_rules(tab, show_tabs=False)
                elif btn.action.startswith("select_"):
                    game_key = btn.action.removeprefix("select_")
                    self.nav.switch_to(game_key)
                return
