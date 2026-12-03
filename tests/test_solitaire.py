"""Automated unit and rendering tests for Klondike Solitaire and the Game Selection Hub."""

from __future__ import annotations

import os
import random
import unittest

from core.cards import Card, Suit
from games.solitaire.state import SolitaireCard, SolitaireGame


def sc(suit: Suit, sol_rank: int, face_up: bool = True) -> SolitaireCard:
    # Convert solitaire rank (1=A, 2=2, 3..13) to Card rank
    card_rank = 14 if sol_rank == 1 else (15 if sol_rank == 2 else sol_rank)
    return SolitaireCard(card=Card(suit=suit, rank=card_rank), face_up=face_up)


class TestSolitaire(unittest.TestCase):
    def test_initial_deal_integrity(self) -> None:
        game = SolitaireGame(draw_count=1, rng=random.Random(101))
        self.assertEqual(len(game.stock), 24)
        self.assertEqual(len(game.waste), 0)
        self.assertEqual([len(col) for col in game.tableau], [1, 2, 3, 4, 5, 6, 7])
        all_cards = list(game.stock)
        for col in game.tableau:
            self.assertTrue(col[-1].face_up)
            self.assertTrue(all(not c.face_up for c in col[:-1]))
            all_cards.extend(c.card for c in col)
        self.assertEqual(len(set(all_cards)), 52)

    def test_stock_draw_and_recycle(self) -> None:
        game = SolitaireGame(draw_count=3, rng=random.Random(7))
        original_order = list(game.stock)
        # Draw all 24 cards in 8 draws of 3
        for _ in range(8):
            self.assertTrue(game.draw_from_stock())
        self.assertEqual(len(game.stock), 0)
        self.assertEqual(len(game.waste), 24)
        # Recycle back to stock in original order
        self.assertTrue(game.draw_from_stock())
        self.assertEqual(game.stock, original_order)
        self.assertEqual(len(game.waste), 0)

    def test_tableau_and_foundation_rules_plus_undo(self) -> None:
        game = SolitaireGame(rng=random.Random(1))
        game.stock.clear()
        game.waste.clear()
        game.foundations = [[] for _ in range(4)]
        game.tableau = [
            [sc(Suit.CLUB, 10, face_up=False), sc(Suit.HEART, 6, face_up=True)],
            [sc(Suit.SPADE, 7, face_up=True)],
            [],
            [sc(Suit.SPADE, 13, face_up=True), sc(Suit.DIAMOND, 12, face_up=True)],
            [sc(Suit.SPADE, 1, face_up=True)],
            [],
            [],
        ]

        # Move ♥6 onto ♠7 -> reveals ♣10
        self.assertTrue(game.move_tableau_to_tableau(0, 1, 1))
        self.assertTrue(game.tableau[0][0].face_up)
        self.assertEqual(len(game.tableau[1]), 2)

        # Undo restores ♣10 back to face_down
        self.assertTrue(game.undo())
        self.assertFalse(game.tableau[0][0].face_up)
        self.assertEqual(len(game.tableau[1]), 1)

        # Non-King cannot go to empty col 2
        self.assertFalse(game.move_tableau_to_tableau(0, 1, 2))
        # King + Queen stack CAN move to empty col 2
        self.assertTrue(game.move_tableau_to_tableau(3, 0, 2))
        self.assertEqual(len(game.tableau[2]), 2)

        # Ace moves to foundation 0
        self.assertTrue(game.move_tableau_to_foundation(4, 0))
        self.assertEqual(len(game.foundations[0]), 1)

    def test_auto_complete_to_victory(self) -> None:
        game = SolitaireGame(rng=random.Random(2))
        game.stock.clear()
        game.waste.clear()
        game.foundations = [[] for _ in range(4)]
        # Place all 52 cards face-up in 4 descending columns (K down to A)
        game.tableau = [[] for _ in range(7)]
        for idx, suit in enumerate((Suit.SPADE, Suit.HEART, Suit.DIAMOND, Suit.CLUB)):
            game.tableau[idx] = [sc(suit, r, face_up=True) for r in range(13, 0, -1)]

        self.assertTrue(game.can_auto_complete())
        hint = game.get_hint()
        self.assertIsNotNone(hint)

        steps = 0
        while not game.won:
            res = game.step_auto_complete()
            self.assertIsNotNone(res)
            steps += 1
            self.assertLessEqual(steps, 52)
        self.assertEqual(steps, 52)
        self.assertTrue(game.won)

    def test_headless_rendering_menu_and_solitaire(self) -> None:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ["SDL_AUDIODRIVER"] = "dummy"
        import pygame
        from core.ui import SCREEN_H, SCREEN_W, CardUI
        from games.menu import GameMenuRenderer
        from games.solitaire.renderer import (
            DragState,
            SolitaireRenderer,
            SolitaireUIState,
        )

        pygame.init()
        try:
            screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
            ui_kit = CardUI(SCREEN_W, SCREEN_H)
            menu_r = GameMenuRenderer(ui_kit)
            sol_r = SolitaireRenderer(ui_kit)

            # 1. Game Selection Hub
            menu_btns = []
            menu_r.render(screen, menu_btns, (350, 400), muted=False)
            self.assertGreaterEqual(len(menu_btns), 3)

            # 2. Active Solitaire board with draw, hint, and drag state
            game = SolitaireGame(draw_count=3, rng=random.Random(9))
            game.draw_from_stock()
            ui = SolitaireUIState()
            ui.hint = game.get_hint()
            ui.hint_timer = 2.0
            ui.drag = DragState(
                source_kind="waste",
                source_index=0,
                card_index=len(game.waste) - 1,
                cards=[game.waste[-1]],
                offset_x=40,
                offset_y=50,
                mouse_x=500,
                mouse_y=360,
                start_mouse_x=320,
                start_mouse_y=120,
                is_dragging=True,
            )
            sol_r.render(screen, game, ui, (500, 360), muted=False)
            self.assertEqual(len(ui.foundation_rects), 4)
            self.assertEqual(len(ui.tableau_slot_rects), 7)

            # 3. Victory screen with confetti
            game.won = True
            sol_r.spawn_confetti(ui, count=40)
            sol_r.render(screen, game, ui, (640, 400), muted=False)
        finally:
            pygame.quit()


if __name__ == "__main__":
    unittest.main()
