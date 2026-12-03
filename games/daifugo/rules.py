"""Daifugo rules configuration, move validation, and legal move generation."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from itertools import combinations

from core.cards import (
    JOKER_RANK,
    MAX_NORMAL_RANK,
    MIN_NORMAL_RANK,
    Card,
    Suit,
)


class MoveType(Enum):
    SINGLE = "single"
    SET = "set"
    STAIRS = "stairs"


@dataclass
class RulesConfig:
    joker_count: int = 2
    revolution: bool = True
    eight_giri: bool = True
    stairs: bool = True
    shibari: bool = True
    spade3_return: bool = True
    miyako_ochi: bool = True
    foul_finish: bool = True


@dataclass(frozen=True)
class Play:
    cards: tuple[Card, ...]
    move_type: MoveType
    count: int
    strength: int
    suits: frozenset[Suit]
    is_revolution_trigger: bool = False
    is_eight_giri: bool = False
    is_spade3_return: bool = False
    stairs_start: int | None = None

    @property
    def is_single_joker(self) -> bool:
        return self.count == 1 and self.cards[0].is_joker

    @property
    def has_joker(self) -> bool:
        return any(c.is_joker for c in self.cards)

    def description(self) -> str:
        tags: list[str] = []
        if self.is_spade3_return:
            tags.append("スペ3返し!")
        if self.is_revolution_trigger:
            tags.append("革命!")
        if self.is_eight_giri:
            tags.append("8切り!")

        if self.move_type == MoveType.STAIRS:
            base = f"階段 ({self.count}枚)"
        elif self.move_type == MoveType.SET:
            base = f"{self.count}枚出し"
        else:
            base = f"単体 ({self.cards[0].short_name()})"

        if tags:
            return f"{base} / {' '.join(tags)}"
        return base


def _stairs_strength(start: int, count: int, is_revolution: bool) -> int:
    if is_revolution:
        return (MIN_NORMAL_RANK + MAX_NORMAL_RANK) - (start + count - 1)
    return start


def _valid_stairs_windows(non_jokers: list[Card], total_count: int) -> list[int]:
    if not non_jokers:
        return []
    suit = non_jokers[0].suit
    if any(c.suit != suit for c in non_jokers):
        return []
    ranks = [c.rank for c in non_jokers]
    if len(set(ranks)) != len(ranks):
        return []

    min_r = min(ranks)
    max_r = max(ranks)
    if max_r - min_r >= total_count:
        return []

    low_start = max(MIN_NORMAL_RANK, max_r - total_count + 1)
    high_start = min(min_r, MAX_NORMAL_RANK - total_count + 1)
    if low_start > high_start:
        return []
    return list(range(low_start, high_start + 1))


def _order_stairs_cards(
    non_jokers: list[Card],
    jokers: list[Card],
    start: int,
    count: int,
) -> tuple[Card, ...]:
    by_rank = {c.rank: c for c in non_jokers}
    joker_iter = iter(jokers)
    ordered: list[Card] = []
    for r in range(start, start + count):
        if r in by_rank:
            ordered.append(by_rank[r])
        else:
            ordered.append(next(joker_iter))
    return tuple(ordered)


def _suits_match_lock(
    cards: tuple[Card, ...],
    move_type: MoveType,
    locked_suits: frozenset[Suit],
) -> bool:
    if not locked_suits:
        return True
    non_jokers = [c for c in cards if not c.is_joker]
    if not non_jokers:
        return True

    if move_type == MoveType.STAIRS:
        return non_jokers[0].suit in locked_suits

    non_joker_suits = {c.suit for c in non_jokers}
    joker_count = len(cards) - len(non_jokers)
    return non_joker_suits.issubset(locked_suits) and (
        len(non_joker_suits) + joker_count >= len(locked_suits)
    )


def compute_next_suit_lock(
    prev_play: Play | None,
    new_play: Play,
    current_lock: frozenset[Suit],
    rules: RulesConfig,
) -> frozenset[Suit]:
    if not rules.shibari:
        return frozenset()
    if current_lock:
        return current_lock
    if prev_play is None:
        return frozenset()
    if (
        prev_play.suits
        and new_play.suits
        and not prev_play.has_joker
        and not new_play.has_joker
        and prev_play.suits == new_play.suits
    ):
        return new_play.suits
    if (
        prev_play.move_type == MoveType.STAIRS
        and new_play.move_type == MoveType.STAIRS
        and prev_play.suits
        and prev_play.suits == new_play.suits
    ):
        return new_play.suits
    return frozenset()


def evaluate_selection(
    selected: list[Card] | tuple[Card, ...],
    table_play: Play | None,
    is_revolution: bool,
    locked_suits: frozenset[Suit],
    rules: RulesConfig,
) -> tuple[Play | None, str]:
    if not selected:
        return None, "カードを選択してください"

    cards = list(selected)
    count = len(cards)
    jokers = [c for c in cards if c.is_joker]
    non_jokers = [c for c in cards if not c.is_joker]

    if table_play is not None and count != table_play.count:
        return None, f"場の枚数（{table_play.count}枚）と同じ枚数が必要です"

    if (
        table_play is not None
        and table_play.is_single_joker
        and rules.spade3_return
        and count == 1
        and cards[0].is_spade_3
    ):
        play = Play(
            cards=(cards[0],),
            move_type=MoveType.SINGLE,
            count=1,
            strength=JOKER_RANK + 1,
            suits=frozenset({Suit.SPADE}),
            is_revolution_trigger=False,
            is_eight_giri=False,
            is_spade3_return=True,
        )
        return play, ""

    if count == 1:
        if table_play is not None and table_play.move_type != MoveType.SINGLE:
            return None, "場の出し方と一致していません"
        card = cards[0]
        if not _suits_match_lock((card,), MoveType.SINGLE, locked_suits):
            suits_str = "".join(s.symbol for s in sorted(locked_suits))
            return None, f"スート縛り中（{suits_str} のみ出せます）"

        strength = card.strength(is_revolution)
        if table_play is not None and strength <= table_play.strength:
            return None, "場のカードより強いカードを出してください"

        play = Play(
            cards=(card,),
            move_type=MoveType.SINGLE,
            count=1,
            strength=strength,
            suits=frozenset() if card.is_joker else frozenset({card.suit}),
            is_revolution_trigger=False,
            is_eight_giri=rules.eight_giri and card.is_eight,
            is_spade3_return=False,
        )
        return play, ""

    ranks_set = {c.rank for c in non_jokers}
    is_valid_set = len(ranks_set) <= 1

    stairs_windows: list[int] = []
    if rules.stairs and count >= 3:
        stairs_windows = _valid_stairs_windows(non_jokers, count)

    if table_play is not None:
        if table_play.move_type == MoveType.STAIRS:
            if not stairs_windows:
                return None, "場が階段のため、同じ枚数の階段を出す必要があります"
            is_valid_set = False
        elif table_play.move_type == MoveType.SET:
            if not is_valid_set:
                return None, "場と同じ枚数のペア/複数出しが必要です"
            stairs_windows = []

    if is_valid_set:
        ordered = tuple(sorted(non_jokers, key=lambda c: int(c.suit)) + jokers)
        if not _suits_match_lock(ordered, MoveType.SET, locked_suits):
            suits_str = "".join(s.symbol for s in sorted(locked_suits))
            return None, f"スート縛り中（{suits_str} の組み合わせが必要）"

        strength = (
            JOKER_RANK
            if not non_jokers
            else non_jokers[0].strength(is_revolution)
        )
        if table_play is not None and strength <= table_play.strength:
            return None, "場のカードより強い組み合わせを出してください"

        suits = frozenset(c.suit for c in non_jokers)
        play = Play(
            cards=ordered,
            move_type=MoveType.SET,
            count=count,
            strength=strength,
            suits=suits,
            is_revolution_trigger=rules.revolution and count >= 4,
            is_eight_giri=rules.eight_giri and any(c.is_eight for c in non_jokers),
            is_spade3_return=False,
        )
        return play, ""

    if stairs_windows:
        suit = non_jokers[0].suit
        if not _suits_match_lock(tuple(cards), MoveType.STAIRS, locked_suits):
            suits_str = "".join(s.symbol for s in sorted(locked_suits))
            return None, f"スート縛り中（{suits_str} の階段が必要）"

        candidate_windows = []
        for start in stairs_windows:
            st = _stairs_strength(start, count, is_revolution)
            if table_play is None or st > table_play.strength:
                candidate_windows.append((st, start))

        if not candidate_windows:
            return None, "場の階段より強い階段を出してください"

        best_strength, best_start = max(candidate_windows, key=lambda x: x[0])
        ordered = _order_stairs_cards(non_jokers, jokers, best_start, count)
        play = Play(
            cards=ordered,
            move_type=MoveType.STAIRS,
            count=count,
            strength=best_strength,
            suits=frozenset({suit}),
            is_revolution_trigger=rules.revolution and count >= 4,
            is_eight_giri=rules.eight_giri and any(c.is_eight for c in non_jokers),
            is_spade3_return=False,
            stairs_start=best_start,
        )
        return play, ""

    if rules.stairs and count >= 3:
        return None, "同じ数字の組、または同じスートの連番（階段）を選んでください"
    return None, "同じ数字のカードを選んでください"


def is_foul_finish(
    play: Play,
    remaining_hand_count: int,
    is_revolution: bool,
    rules: RulesConfig,
) -> tuple[bool, str]:
    if not rules.foul_finish or remaining_hand_count > 0:
        return False, ""

    if play.has_joker:
        return True, "ジョーカー上がり"
    if rules.eight_giri and play.is_eight_giri:
        return True, "8切り上がり"

    eff_rev = is_revolution ^ play.is_revolution_trigger
    non_jokers = [c for c in play.cards if not c.is_joker]
    if not eff_rev:
        if any(c.rank == 15 for c in non_jokers):
            return True, "2上がり"
    else:
        if not play.is_spade3_return and any(c.rank == 3 for c in non_jokers):
            return True, "革命中の3上がり"

    return False, ""


def recompute_play_strength(play: Play, is_revolution: bool) -> Play:
    if play.move_type == MoveType.STAIRS and play.stairs_start is not None:
        new_strength = _stairs_strength(play.stairs_start, play.count, is_revolution)
    elif play.move_type == MoveType.SET:
        non_jokers = [c for c in play.cards if not c.is_joker]
        new_strength = (
            JOKER_RANK
            if not non_jokers
            else non_jokers[0].strength(is_revolution)
        )
    else:
        new_strength = play.cards[0].strength(is_revolution)

    return Play(
        cards=play.cards,
        move_type=play.move_type,
        count=play.count,
        strength=new_strength,
        suits=play.suits,
        is_revolution_trigger=play.is_revolution_trigger,
        is_eight_giri=play.is_eight_giri,
        is_spade3_return=play.is_spade3_return,
        stairs_start=play.stairs_start,
    )


def generate_legal_plays(
    hand: list[Card],
    table_play: Play | None,
    is_revolution: bool,
    locked_suits: frozenset[Suit],
    rules: RulesConfig,
) -> list[Play]:
    jokers = [c for c in hand if c.is_joker]
    non_jokers = [c for c in hand if not c.is_joker]

    results: list[Play] = []
    seen_card_sets: set[frozenset[Card]] = set()

    def try_add(cards_choice: list[Card]) -> None:
        key = frozenset(cards_choice)
        if key in seen_card_sets:
            return
        play, _ = evaluate_selection(
            cards_choice, table_play, is_revolution, locked_suits, rules
        )
        if play is not None:
            seen_card_sets.add(key)
            results.append(play)

    if table_play is None or table_play.move_type == MoveType.SINGLE:
        for c in hand:
            try_add([c])

    if table_play is None or table_play.move_type == MoveType.SET:
        target_counts = [table_play.count] if table_play is not None else [2, 3, 4]
        by_rank: dict[int, list[Card]] = {}
        for c in non_jokers:
            by_rank.setdefault(c.rank, []).append(c)

        for rank_cards in by_rank.values():
            for cnt in target_counts:
                min_k = max(1, cnt - len(jokers))
                max_k = min(len(rank_cards), cnt)
                for k in range(min_k, max_k + 1):
                    j_need = cnt - k
                    j_slice = jokers[:j_need]
                    for comb in combinations(rank_cards, k):
                        try_add(list(comb) + j_slice)

        if len(jokers) >= 2 and 2 in target_counts:
            try_add(jokers[:2])

    if rules.stairs and (table_play is None or table_play.move_type == MoveType.STAIRS):
        by_suit: dict[Suit, list[Card]] = {}
        for c in non_jokers:
            by_suit.setdefault(c.suit, []).append(c)

        for suit_cards in by_suit.values():
            by_rank_map = {c.rank: c for c in suit_cards}
            lengths = (
                [table_play.count]
                if table_play is not None
                else list(range(3, min(len(suit_cards) + len(jokers), 6) + 1))
            )
            for length in lengths:
                for start in range(MIN_NORMAL_RANK, MAX_NORMAL_RANK - length + 2):
                    present = [
                        by_rank_map[r]
                        for r in range(start, start + length)
                        if r in by_rank_map
                    ]
                    missing = length - len(present)
                    if present and missing <= len(jokers):
                        try_add(present + jokers[:missing])

    return results
