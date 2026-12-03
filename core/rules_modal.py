"""Always-accessible in-game Rules & Controls modal for all games."""

from __future__ import annotations

import pygame

from core.ui import (
    GOLD,
    GOLD_BRIGHT,
    MUTED_TEXT,
    PANEL_BG,
    WHITE,
    Button,
    CardUI,
)

RULE_SECTIONS: dict[str, list[tuple[str, list[str]]]] = {
    "daifugo": [
        (
            "基本ルール・カードの強さ",
            [
                "4人対戦（あなた vs CPU 3人）。手札を一番早く出し切った人が勝ちです。",
                "強さ順：3 < 4 < 5 < 6 < 7 < 8 < 9 < 10 < J < Q < K < A < 2 < ジョーカー",
                "場のカードと同じ枚数・出し方（単体 / ペア・複数 / 階段）で、より強い組を出します。",
                "出せないときや温存したいときは「パス」。全員パスすると場が流れて親から再開します。",
            ],
        ),
        (
            "ローカルルール（タイトル画面で ON/OFF 可能）",
            [
                "革命：4枚以上（同数字や4枚階段）を出すと強さが反転（ジョーカーは常に最強）。",
                "8切り：8を含むカードを出すと即座に場が流れ、自分のターンから再開できます。",
                "階段：同じスートで3枚以上の連番（例：♠4-♠5-♠6）。ジョーカー代用も可能。",
                "スート縛り：同じスート構成が2回連続すると、場が流れるまでそのスート限定。",
                "スペ3返し：ジョーカー単体に対して ♠3 単体で返して場を流せます。",
                "階級・カード交換・都落ち：2戦目以降に大富豪⇔大貧民(2枚)、富豪⇔貧民(1枚)で交換。",
                "反則上がり：ジョーカー・8(8切りON時)・最強札(通常2 / 革命中3)での上がりは最下位に。",
            ],
        ),
        (
            "操作方法",
            [
                "左クリック：カード選択 / 解除　｜　右クリック / Esc：選択解除",
                "Enter / Space：出す　｜　P：パス　｜　M：ミュート　｜　F1：ルール説明",
            ],
        ),
    ],
    "solitaire": [
        (
            "目的と基本ルール（クロンダイク）",
            [
                "右上の4つの「組札」に、スートごとに A → 2 → 3 → … → K の昇順で全52枚を集めるとクリア！",
                "下の7列の「場札」では、赤と黒を交互にしながら降順（例：♥6 を ♠7 の下）で重ねられます。",
                "空いた場札の列には、K（キング）または K を先頭にした連番の列だけを置けます。",
                "表向きのカードを移動して裏向きのカードが一番上になると、自動でめくられます。",
            ],
        ),
        (
            "山札・便利機能",
            [
                "左上の「山札」をクリックするとカードをめくれます（1枚引き / 3枚引きを上部で切替可能）。",
                "ヒント (H)：おすすめの移動元と移動先を水色でハイライト表示します。",
                "戻す (Z)：何手でも元に戻せます。",
                "自動完成：山札・めくり札が空になり場札がすべて表向きになると一括クリアボタンが出現します。",
            ],
        ),
        (
            "操作方法",
            [
                "ドラッグ＆ドロップ または クリック選択→移動先クリックで移動できます。",
                "ダブルクリック / 右クリック：組札や場札へ自動で最適移動します。",
                "Z / U：戻す　｜　H：ヒント　｜　N：新規ゲーム　｜　Space：自動完成　｜　F1：ルール説明",
            ],
        ),
    ],
    "blackjack": [
        (
            "目的とカードの数え方（21）",
            [
                "手札の合計を 21 を超えない範囲でできるだけ 21 に近づけ、ディーラーと勝負します。",
                "2〜10 はそのままの数字、J・Q・K は 10、A（エース）は 1 または 11 として有利な方を自動計算。",
                "21 を超えると「バースト」となり即負けです。ディーラーは 17 以上になるまで必ず引きます。",
                "最初の2枚で 21（A + 10/J/Q/K）になると「ブラックジャック」で 1.5倍配当！",
            ],
        ),
        (
            "アクション説明",
            [
                "ヒット (H)：カードをもう1枚引きます。",
                "スタンド (S)：現在の合計で確定し、ディーラーと勝負します。",
                "ダブル (D)：最初の2枚のとき、賭け金を2倍にして1枚だけ引き自動スタンドします。",
                "スプリット (P)：最初の2枚が同じ点数のとき、2組の手札に分けて別々に勝負できます。",
            ],
        ),
        (
            "チップ・操作方法",
            [
                "チップをクリックして賭け金を設定し、「ディール (Enter)」でゲーム開始（6デッキシュー）。",
                "チップが 0 になっても「チップ補充」ボタンからいつでも $1,000 を補充できます。",
                "Enter：ディール / 次へ　｜　H：ヒット　｜　S：スタンド　｜　D：ダブル　｜　P：スプリット",
            ],
        ),
    ],
}

TAB_LABELS = [
    ("daifugo", "大富豪"),
    ("solitaire", "ソリティア"),
    ("blackjack", "ブラックジャック"),
]


class RulesModal:
    """Draws and handles state for the always-available Rules Help popup."""

    def __init__(self, ui_kit: CardUI) -> None:
        self.ui_kit = ui_kit
        self.width = ui_kit.width
        self.height = ui_kit.height
        self.is_open: bool = False
        self.active_tab: str = "daifugo"
        self.show_tabs: bool = False
        self.buttons: list[Button] = []
        self.panel_rect: pygame.Rect = pygame.Rect(0, 0, 880, 624)

    def open(self, tab: str, show_tabs: bool = False) -> None:
        if tab in RULE_SECTIONS:
            self.active_tab = tab
        self.show_tabs = show_tabs
        self.is_open = True

    def close(self) -> None:
        self.is_open = False

    def handle_click(self, pos: tuple[int, int]) -> bool:
        if not self.is_open:
            return False
        for btn in self.buttons:
            if not btn.disabled and btn.rect.collidepoint(pos):
                if btn.action == "rules_close":
                    self.close()
                elif btn.action.startswith("rules_tab_"):
                    self.active_tab = btn.action.removeprefix("rules_tab_")
                return True
        if not self.panel_rect.collidepoint(pos):
            self.close()
        return True

    def render(self, screen: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        if not self.is_open:
            return

        self.buttons.clear()

        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 165))
        screen.blit(dim, (0, 0))

        pw, ph = 880, 624
        px = (self.width - pw) // 2
        py = (self.height - ph) // 2
        self.panel_rect = pygame.Rect(px, py, pw, ph)

        panel = pygame.Surface((pw, ph), pygame.SRCALPHA)
        pygame.draw.rect(panel, PANEL_BG, panel.get_rect(), border_radius=20)
        pygame.draw.rect(panel, GOLD, panel.get_rect(), width=2, border_radius=20)
        screen.blit(panel, (px, py))

        game_title = dict(TAB_LABELS).get(self.active_tab, "")
        header_text = (
            "ルール説明・操作ガイド"
            if self.show_tabs
            else f"{game_title} — ルール説明・操作ガイド"
        )
        title = self.ui_kit.font(25, bold=True).render(header_text, True, GOLD_BRIGHT)
        screen.blit(title, (px + 30, py + 20))

        close_x = Button(
            rect=pygame.Rect(px + pw - 114, py + 18, 86, 34),
            label="閉じる",
            action="rules_close",
            color=(96, 52, 50),
            hover_color=(128, 68, 66),
            font_size=15,
        )
        self.buttons.append(close_x)
        self.ui_kit.draw_button(screen, close_x, mouse_pos)

        if self.show_tabs:
            tab_y = py + 66
            tab_w = 258
            tab_gap = 20
            start_tx = px + (pw - (tab_w * 3 + tab_gap * 2)) // 2
            for i, (tab_key, label) in enumerate(TAB_LABELS):
                is_cur = self.active_tab == tab_key
                btn = Button(
                    rect=pygame.Rect(start_tx + i * (tab_w + tab_gap), tab_y, tab_w, 40),
                    label=label,
                    action=f"rules_tab_{tab_key}",
                    color=(36, 86, 62) if is_cur else (28, 46, 40),
                    hover_color=(50, 110, 80) if is_cur else (42, 68, 58),
                    active=is_cur,
                    font_size=17,
                )
                self.buttons.append(btn)
                self.ui_kit.draw_button(screen, btn, mouse_pos)
            divider_y = tab_y + 52
        else:
            divider_y = py + 66

        pygame.draw.line(screen, (64, 108, 84), (px + 28, divider_y), (px + pw - 28, divider_y), 1)

        cy = divider_y + 18
        sections = RULE_SECTIONS.get(self.active_tab, [])
        for heading, bullets in sections:
            h_surf = self.ui_kit.font(17, bold=True).render(f"■ {heading}", True, GOLD_BRIGHT)
            screen.blit(h_surf, (px + 34, cy))
            cy += 28
            for line in bullets:
                l_surf = self.ui_kit.font(14).render(f"•  {line}", True, WHITE)
                screen.blit(l_surf, (px + 48, cy))
                cy += 24
            cy += 12

        footer = self.ui_kit.font(13).render("Esc キー または 外側クリックでも閉じられます", True, MUTED_TEXT)
        screen.blit(footer, footer.get_rect(center=(self.width // 2, py + ph - 22)))
