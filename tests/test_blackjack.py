"""Automated tests for Blackjack (21) state machine, Rules modal, and headless rendering."""

from __future__ import annotations

import os
import random
import unittest

from core.cards import Card, Suit
from games.blackjack.state import BJPhase, BlackjackGame, hand_score


def bj_card(suit: Suit, sol_rank: int) -> Card:
    card_rank = 14 if sol_rank == 1 else (15 if sol_rank == 2 else sol_rank)
    return Card(suit=suit, rank=card_rank)


class TestBlackjack(unittest.TestCase):
    def test_hand_score_soft_and_hard_aces(self) -> None:
        self.assertEqual(hand_score([bj_card(Suit.SPADE, 1), bj_card(Suit.HEART, 6)]), (17, True))
        self.assertEqual(
            hand_score([bj_card(Suit.SPADE, 1), bj_card(Suit.HEART, 6), bj_card(Suit.CLUB, 10)]),
            (17, False),
        )
        self.assertEqual(
            hand_score([bj_card(Suit.SPADE, 1), bj_card(Suit.HEART, 1), bj_card(Suit.DIAMOND, 9)]),
            (21, True),
        )
        self.assertEqual(
            hand_score([bj_card(Suit.SPADE, 13), bj_card(Suit.HEART, 12), bj_card(Suit.CLUB, 5)]),
            (25, False),
        )

    def test_natural_blackjack_payout_3_to_2(self) -> None:
        game = BlackjackGame(rng=random.Random(1))
        # Stack shoe top (popped from end): P1=A, D1=9, P2=K, D2=8
        game.shoe.extend([
            bj_card(Suit.CLUB, 8),
            bj_card(Suit.HEART, 13),
            bj_card(Suit.DIAMOND, 9),
            bj_card(Suit.SPADE, 1),
        ])
        self.assertTrue(game.add_bet(100))
        ok, err = game.deal()
        self.assertTrue(ok, err)
        self.assertEqual(game.phase, BJPhase.SETTLED)
        self.assertEqual(game.player_hands[0].outcome, "blackjack")
        self.assertEqual(game.player_hands[0].net, 150)
        # Started with 1000, bet 100 -> 900, won 250 -> 1150
        self.assertEqual(game.chips, 1150)

    def test_double_down_and_dealer_stands_on_17(self) -> None:
        game = BlackjackGame(rng=random.Random(2))
        # Popped order: P1=5, D1=10, P2=6, D2=7 (dealer 17), P_double=9 (player 20)
        game.shoe.extend([
            bj_card(Suit.CLUB, 9),
            bj_card(Suit.DIAMOND, 7),
            bj_card(Suit.HEART, 6),
            bj_card(Suit.SPADE, 10),
            bj_card(Suit.SPADE, 5),
        ])
        self.assertTrue(game.add_bet(100))
        ok, _ = game.deal()
        self.assertTrue(ok)
        self.assertEqual(game.phase, BJPhase.PLAYER_TURN)
        self.assertTrue(game.can_double())
        self.assertTrue(game.double_down())
        self.assertEqual(game.phase, BJPhase.DEALER_TURN)
        # Dealer has 17 -> stands immediately and settles
        self.assertFalse(game.step_dealer())
        self.assertEqual(game.phase, BJPhase.SETTLED)
        self.assertEqual(game.player_hands[0].outcome, "win")
        self.assertEqual(game.player_hands[0].net, 200)
        self.assertEqual(game.chips, 1200)

    def test_split_pair_and_settle_two_hands(self) -> None:
        game = BlackjackGame(rng=random.Random(3))
        # Popped order: P1=8, D1=10, P2=8, D2=8 (dealer 18),
        # Split draws: H0_draw=10 (18 -> push), H1_draw=11? Use J(10) -> 18, let's give H1_draw=2 then hit 9 -> 19 (win)
        game.shoe.extend([
            bj_card(Suit.DIAMOND, 9),  # H1 hit -> 19
            bj_card(Suit.CLUB, 2),     # H1 split draw -> 10
            bj_card(Suit.HEART, 10),   # H0 split draw -> 18
            bj_card(Suit.CLUB, 8),     # D2 -> dealer 18
            bj_card(Suit.HEART, 8),    # P2
            bj_card(Suit.SPADE, 10),   # D1
            bj_card(Suit.SPADE, 8),    # P1
        ])
        self.assertTrue(game.add_bet(100))
        game.deal()
        self.assertTrue(game.can_split())
        self.assertTrue(game.split())
        self.assertEqual(len(game.player_hands), 2)
        self.assertEqual(game.chips, 800)  # Two $100 bets active

        # Stand Hand 0 (18)
        self.assertTrue(game.stand())
        self.assertEqual(game.active_hand_index, 1)
        # Hit Hand 1 (10 + 9 = 19) and stand
        self.assertTrue(game.hit())
        self.assertTrue(game.stand())
        self.assertEqual(game.phase, BJPhase.DEALER_TURN)
        self.assertFalse(game.step_dealer())
        self.assertEqual(game.phase, BJPhase.SETTLED)
        self.assertEqual(game.player_hands[0].outcome, "push")
        self.assertEqual(game.player_hands[1].outcome, "win")
        self.assertEqual(game.chips, 1100)  # 800 + 100 (push) + 200 (win)

    def test_headless_rendering_blackjack_menu_and_rules_modal(self) -> None:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ["SDL_AUDIODRIVER"] = "dummy"
        import pygame
        from core.rules_modal import RulesModal
        from core.ui import SCREEN_H, SCREEN_W, CardUI
        from games.blackjack.renderer import BlackjackRenderer, BlackjackUIState
        from games.menu import GameMenuRenderer
        from main import TrumpCollectionApp

        pygame.init()
        try:
            screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
            ui_kit = CardUI(SCREEN_W, SCREEN_H)
            menu_r = GameMenuRenderer(ui_kit)
            bj_r = BlackjackRenderer(ui_kit)
            modal = RulesModal(ui_kit)

            # 1. 3-game menu with individual Rules buttons and Quit button (no top-right open_rules)
            menu_btns = []
            menu_r.render(screen, menu_btns, (640, 420), muted=False)
            actions = {b.action for b in menu_btns}
            self.assertTrue(
                {"select_daifugo", "select_solitaire", "select_blackjack",
                 "rules_daifugo", "rules_solitaire", "rules_blackjack", "quit_app"}.issubset(actions)
            )
            self.assertNotIn("open_rules", actions)

            # 2. Blackjack Betting, Player Turn, and Settled renders
            game = BlackjackGame(rng=random.Random(10))
            ui = BlackjackUIState()
            bj_r.render(screen, game, ui, (640, 710), muted=False)
            self.assertEqual(len(ui.chip_buttons), 5)

            game.add_bet(100)
            game.deal()
            bj_r.render(screen, game, ui, (640, 710), muted=False)

            # 3. Rules modal (both per-game single mode & menu tabbed mode)
            for tab in ("daifugo", "solitaire", "blackjack"):
                modal.open(tab, show_tabs=False)
                modal.render(screen, (640, 400))
            modal.open("blackjack", show_tabs=True)
            modal.render(screen, (640, 400))

            # 4. Scene switching through TrumpCollectionApp
            app = TrumpCollectionApp()
            for key in ("daifugo", "solitaire", "blackjack", "menu"):
                app.switch_to(key)
                app.current_scene.update(0.016)
                app.current_scene.render(app.screen, (640, 400))
        finally:
            pygame.quit()


if __name__ == "__main__":
    unittest.main()
