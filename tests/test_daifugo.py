"""Automated unit and integration tests for Daifugo rules, AI, state machine, and rendering."""

from __future__ import annotations

import os
import random
import unittest

from core.cards import Card, Suit
from games.daifugo.ai import choose_ai_play
from games.daifugo.rules import (
    MoveType,
    RulesConfig,
    compute_next_suit_lock,
    evaluate_selection,
    generate_legal_plays,
    is_foul_finish,
    recompute_play_strength,
)
from games.daifugo.state import DaifugoGame, Phase, RankTitle


def c(suit: Suit, rank: int, jid: int = 0) -> Card:
    return Card(suit=suit, rank=rank, joker_id=jid)


class TestDaifugoRules(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = RulesConfig()

    def test_single_strength_normal_and_revolution(self) -> None:
        p3, _ = evaluate_selection([c(Suit.SPADE, 3)], None, False, frozenset(), self.rules)
        assert p3 is not None
        # 4 beats 3 normally
        p4, _ = evaluate_selection([c(Suit.HEART, 4)], p3, False, frozenset(), self.rules)
        self.assertIsNotNone(p4)
        # 2 beats A normally
        pA, _ = evaluate_selection([c(Suit.HEART, 14)], None, False, frozenset(), self.rules)
        p2, _ = evaluate_selection([c(Suit.CLUB, 15)], pA, False, frozenset(), self.rules)
        self.assertIsNotNone(p2)
        # Under revolution, 3 beats 2, and Joker still beats 3
        p2_rev, _ = evaluate_selection([c(Suit.CLUB, 15)], None, True, frozenset(), self.rules)
        p3_rev, _ = evaluate_selection([c(Suit.HEART, 3)], p2_rev, True, frozenset(), self.rules)
        self.assertIsNotNone(p3_rev)
        pjk_rev, _ = evaluate_selection([c(Suit.JOKER, 16, 0)], p3_rev, True, frozenset(), self.rules)
        self.assertIsNotNone(pjk_rev)

    def test_spade3_return(self) -> None:
        jk_play, _ = evaluate_selection([c(Suit.JOKER, 16, 0)], None, False, frozenset(), self.rules)
        assert jk_play is not None
        # Regular 2 cannot beat Joker
        p2, _ = evaluate_selection([c(Suit.SPADE, 15)], jk_play, False, frozenset(), self.rules)
        self.assertIsNone(p2)
        # Spade 3 beats single Joker
        sp3, _ = evaluate_selection([c(Suit.SPADE, 3)], jk_play, False, frozenset(), self.rules)
        assert sp3 is not None
        self.assertTrue(sp3.is_spade3_return)

    def test_stairs_and_joker_wildcards(self) -> None:
        s1, _ = evaluate_selection(
            [c(Suit.SPADE, 3), c(Suit.SPADE, 4), c(Suit.SPADE, 5)],
            None,
            False,
            frozenset(),
            self.rules,
        )
        assert s1 is not None
        self.assertEqual(s1.move_type, MoveType.STAIRS)
        # ♠4, ♠5, JK should beat ♠3-♠4-♠5 by interpreting JK as ♠6
        s2, _ = evaluate_selection(
            [c(Suit.SPADE, 4), c(Suit.SPADE, 5), c(Suit.JOKER, 16, 0)],
            s1,
            False,
            frozenset(),
            self.rules,
        )
        assert s2 is not None
        self.assertEqual(s2.move_type, MoveType.STAIRS)
        self.assertEqual(s2.stairs_start, 4)

    def test_revolution_strength_recompute(self) -> None:
        four_fives = [
            c(Suit.SPADE, 5),
            c(Suit.HEART, 5),
            c(Suit.DIAMOND, 5),
            c(Suit.CLUB, 5),
        ]
        play, _ = evaluate_selection(four_fives, None, False, frozenset(), self.rules)
        assert play is not None
        self.assertTrue(play.is_revolution_trigger)
        # Flip to revolution and recompute table strength
        table_after = recompute_play_strength(play, is_revolution=True)
        four_fours = [
            c(Suit.SPADE, 4),
            c(Suit.HEART, 4),
            c(Suit.DIAMOND, 4),
            c(Suit.CLUB, 4),
        ]
        four_sixes = [
            c(Suit.SPADE, 6),
            c(Suit.HEART, 6),
            c(Suit.DIAMOND, 6),
            c(Suit.CLUB, 6),
        ]
        # Under revolution, four 4s beat four 5s, while four 6s do NOT
        beat, _ = evaluate_selection(four_fours, table_after, True, frozenset(), self.rules)
        fail, _ = evaluate_selection(four_sixes, table_after, True, frozenset(), self.rules)
        self.assertIsNotNone(beat)
        self.assertIsNone(fail)

    def test_shibari_suit_lock(self) -> None:
        p1, _ = evaluate_selection([c(Suit.HEART, 4)], None, False, frozenset(), self.rules)
        p2, _ = evaluate_selection([c(Suit.HEART, 7)], p1, False, frozenset(), self.rules)
        assert p1 is not None and p2 is not None
        lock = compute_next_suit_lock(p1, p2, frozenset(), self.rules)
        self.assertEqual(lock, frozenset({Suit.HEART}))

        # Spade 9 rejected under Heart lock; Heart 9 accepted
        bad, _ = evaluate_selection([c(Suit.SPADE, 9)], p2, False, lock, self.rules)
        good, _ = evaluate_selection([c(Suit.HEART, 9)], p2, False, lock, self.rules)
        self.assertIsNone(bad)
        self.assertIsNotNone(good)

    def test_foul_finish(self) -> None:
        p2, _ = evaluate_selection([c(Suit.SPADE, 15)], None, False, frozenset(), self.rules)
        assert p2 is not None
        foul, reason = is_foul_finish(p2, 0, False, self.rules)
        self.assertTrue(foul)
        self.assertIn("2上がり", reason)

        p8, _ = evaluate_selection([c(Suit.CLUB, 8)], None, False, frozenset(), self.rules)
        assert p8 is not None
        foul8, _ = is_foul_finish(p8, 0, False, self.rules)
        self.assertTrue(foul8)

        p7, _ = evaluate_selection([c(Suit.CLUB, 7)], None, False, frozenset(), self.rules)
        assert p7 is not None
        foul7, _ = is_foul_finish(p7, 0, False, self.rules)
        self.assertFalse(foul7)

    def test_full_multi_round_simulation(self) -> None:
        """Simulate 10 consecutive 4-player rounds including card exchanges and Miyako-ochi."""
        rng = random.Random(12345)
        game = DaifugoGame(rules=RulesConfig(), rng=rng)
        game.reset_match()

        for rnd in range(1, 11):
            self.assertEqual(game.round_number, rnd)
            # Handle exchange phase if round >= 2
            if game.phase == Phase.EXCHANGE:
                assert game.exchange_summary is not None
                if game.exchange_summary.waiting_for_human:
                    need = game.exchange_summary.need_to_give
                    ok, err = game.complete_human_exchange(game.players[0].hand[:need])
                    self.assertTrue(ok, err)
                else:
                    ok, err = game.complete_human_exchange([])
                    self.assertTrue(ok, err)

            self.assertEqual(game.phase, Phase.PLAYING)
            total_cards = sum(len(p.hand) for p in game.players)
            self.assertEqual(total_cards, 52 + game.rules.joker_count)

            steps = 0
            while game.phase == Phase.PLAYING:
                steps += 1
                self.assertLess(steps, 1200, "Round exceeded step limit (possible deadlock)")
                cur = game.current_turn
                p = game.players[cur]
                if p.is_human:
                    play = choose_ai_play(
                        p.hand,
                        game.table_play,
                        game.is_revolution,
                        game.locked_suits,
                        game.rules,
                        rng=rng,
                    )
                    if play is None:
                        if game.can_pass(0):
                            ok, err = game.submit_pass(0)
                            self.assertTrue(ok, err)
                        else:
                            legal = generate_legal_plays(
                                p.hand, game.table_play, game.is_revolution, game.locked_suits, game.rules
                            )
                            ok, err = game.submit_play(0, list(legal[0].cards))
                            self.assertTrue(ok, err)
                    else:
                        ok, err = game.submit_play(0, list(play.cards))
                        self.assertTrue(ok, err)
                else:
                    acted = game.step_cpu_turn()
                    self.assertTrue(acted)

            self.assertEqual(game.phase, Phase.ROUND_OVER)
            ranks = {p.new_rank for p in game.players}
            self.assertEqual(
                ranks,
                {RankTitle.DAIFUGO, RankTitle.FUGO, RankTitle.HINMIN, RankTitle.DAIHINMIN},
            )
            game.start_new_round()

    def test_headless_pygame_rendering_all_phases(self) -> None:
        """Render Title, Playing, Exchange, and Round Over screens headlessly without crashing."""
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ["SDL_AUDIODRIVER"] = "dummy"
        import pygame
        from core.ui import SCREEN_H, SCREEN_W, CardUI
        from games.daifugo.renderer import DaifugoRenderer, DaifugoUIState, FloatingBanner

        pygame.init()
        try:
            screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
            ui_kit = CardUI(SCREEN_W, SCREEN_H)
            renderer = DaifugoRenderer(ui_kit)
            game = DaifugoGame(rng=random.Random(7))
            ui = DaifugoUIState()

            # 1. Title screen
            renderer.render(screen, game, ui, (640, 400), muted=False)
            self.assertGreater(len(ui.buttons), 5)

            # 2. Playing screen (with revolution, suit lock, selection, banner)
            game.reset_match()
            game.is_revolution = True
            game.locked_suits = frozenset({Suit.SPADE, Suit.HEART})
            ui.selected_cards = game.players[0].hand[:2]
            ui.banners.append(FloatingBanner(text="革命発動！", color=(255, 95, 95)))
            renderer.render(screen, game, ui, (640, 620), muted=False)
            self.assertEqual(len(ui.human_card_rects), len(game.players[0].hand))

            # 3. Round Over screen
            for idx, rank in enumerate(
                [RankTitle.DAIFUGO, RankTitle.FUGO, RankTitle.HINMIN, RankTitle.DAIHINMIN]
            ):
                game.players[idx].new_rank = rank
                game.players[idx].finished = True
            game.phase = Phase.ROUND_OVER
            renderer.render(screen, game, ui, (640, 400), muted=True)

            # 4. Exchange screen (round 2)
            game.start_new_round()
            self.assertEqual(game.phase, Phase.EXCHANGE)
            renderer.render(screen, game, ui, (640, 400), muted=False)
        finally:
            pygame.quit()


if __name__ == "__main__":
    unittest.main()
