"""CPU AI decision engine for Daifugo."""

from __future__ import annotations

import random

from core.cards import Card, Suit
from games.daifugo.rules import (
    MoveType,
    Play,
    RulesConfig,
    generate_legal_plays,
    is_foul_finish,
)


def _would_leave_only_foul_cards(
    remaining: list[Card],
    eff_rev: bool,
    rules: RulesConfig,
) -> bool:
    if not rules.foul_finish or not remaining:
        return False
    strongest_rank = 3 if eff_rev else 15
    for c in remaining:
        if c.is_joker:
            continue
        if rules.eight_giri and c.rank == 8:
            continue
        if c.rank == strongest_rank:
            continue
        return False
    return True


def choose_ai_play(
    hand: list[Card],
    table_play: Play | None,
    is_revolution: bool,
    locked_suits: frozenset[Suit],
    rules: RulesConfig,
    min_opponent_cards: int = 10,
    rng: random.Random | None = None,
) -> Play | None:
    legal = generate_legal_plays(hand, table_play, is_revolution, locked_suits, rules)
    if not legal:
        return None

    rand = rng if rng is not None else random
    hand_size = len(hand)

    clean_wins: list[Play] = []
    foul_wins: list[Play] = []
    non_wins: list[Play] = []

    for play in legal:
        rem_count = hand_size - play.count
        if rem_count == 0:
            foul, _ = is_foul_finish(play, 0, is_revolution, rules)
            if foul:
                foul_wins.append(play)
            else:
                clean_wins.append(play)
        else:
            non_wins.append(play)

    if clean_wins:
        clean_wins.sort(key=lambda p: (-p.count, p.strength))
        return clean_wins[0]

    if not non_wins:
        if table_play is not None:
            return None
        return foul_wins[0]

    rank_counts: dict[int, int] = {}
    for c in hand:
        if not c.is_joker:
            rank_counts[c.rank] = rank_counts.get(c.rank, 0) + 1

    strongest_normal_rank = 3 if is_revolution else 15

    best_play: Play | None = None
    best_score = -1e9

    for play in non_wins:
        played_set = set(play.cards)
        remaining = [c for c in hand if c not in played_set]
        eff_rev = is_revolution ^ play.is_revolution_trigger

        score = -play.strength * 3.2

        if table_play is None:
            score += play.count * 5.5
            if play.move_type == MoveType.STAIRS:
                score += 4.0
        else:
            score += play.count * 1.5

        if play.is_spade3_return:
            score += 45.0

        jokers_used = sum(1 for c in play.cards if c.is_joker)
        if jokers_used > 0:
            if hand_size > 4 and min_opponent_cards > 2:
                score -= 26.0 * jokers_used
            else:
                score -= 8.0 * jokers_used

        strongest_used = sum(
            1 for c in play.cards if not c.is_joker and c.rank == strongest_normal_rank
        )
        if strongest_used > 0 and hand_size > 4 and min_opponent_cards > 2:
            score -= 11.0 * strongest_used

        if play.is_eight_giri:
            if hand_size <= 6 or table_play is not None:
                score += 12.0
            else:
                score -= 3.0

        if play.is_revolution_trigger and remaining:
            avg_before = sum(c.strength(is_revolution) for c in remaining) / len(remaining)
            avg_after = sum(c.strength(eff_rev) for c in remaining) / len(remaining)
            score += (avg_after - avg_before) * 4.5 + 8.0

        if play.move_type == MoveType.SINGLE and not play.cards[0].is_joker:
            rc = rank_counts.get(play.cards[0].rank, 1)
            if rc >= 2:
                score -= 5.5 * (rc - 1)

        if _would_leave_only_foul_cards(remaining, eff_rev, rules):
            score -= 35.0

        score += rand.uniform(-0.8, 0.8)

        if score > best_score:
            best_score = score
            best_play = play

    assert best_play is not None

    if table_play is not None and min_opponent_cards > 2 and hand_size >= 6:
        jokers_used = sum(1 for c in best_play.cards if c.is_joker)
        if jokers_used > 0 and table_play.strength < 13 and not best_play.is_eight_giri:
            if rand.random() < 0.72:
                return None
        if (
            best_play.strength >= 15
            and table_play.strength <= 10
            and not best_play.is_eight_giri
            and not best_play.is_spade3_return
            and hand_size >= 8
        ):
            if rand.random() < 0.50:
                return None

    return best_play


def choose_strongest_cards(hand: list[Card], count: int) -> list[Card]:
    ordered = sorted(
        hand,
        key=lambda c: (c.strength(False), int(c.suit), c.joker_id),
        reverse=True,
    )
    return ordered[:count]


def choose_weakest_cards_for_ai(hand: list[Card], count: int) -> list[Card]:
    rank_counts: dict[int, int] = {}
    for c in hand:
        if not c.is_joker:
            rank_counts[c.rank] = rank_counts.get(c.rank, 0) + 1

    def discard_priority(c: Card) -> tuple[int, int, int]:
        is_special = 1 if (c.is_joker or c.rank == 8) else 0
        group_size = rank_counts.get(c.rank, 1) if not c.is_joker else 4
        return (is_special, group_size, c.strength(False))

    ordered = sorted(hand, key=discard_priority)
    return ordered[:count]
