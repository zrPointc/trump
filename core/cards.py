"""Card, Suit, and Deck models shared across all games."""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import IntEnum


class Suit(IntEnum):
    SPADE = 0
    HEART = 1
    DIAMOND = 2
    CLUB = 3
    JOKER = 4

    @property
    def symbol(self) -> str:
        return {
            Suit.SPADE: "♠",
            Suit.HEART: "♥",
            Suit.DIAMOND: "♦",
            Suit.CLUB: "♣",
            Suit.JOKER: "★",
        }[self]

    @property
    def jp_name(self) -> str:
        return {
            Suit.SPADE: "スペード",
            Suit.HEART: "ハート",
            Suit.DIAMOND: "ダイヤ",
            Suit.CLUB: "クラブ",
            Suit.JOKER: "ジョーカー",
        }[self]

    @property
    def is_red(self) -> bool:
        return self in (Suit.HEART, Suit.DIAMOND)


# Daifugo natural rank order: 3..10, J=11, Q=12, K=13, A=14, 2=15, JOKER=16
RANK_LABELS: dict[int, str] = {
    3: "3",
    4: "4",
    5: "5",
    6: "6",
    7: "7",
    8: "8",
    9: "9",
    10: "10",
    11: "J",
    12: "Q",
    13: "K",
    14: "A",
    15: "2",
    16: "Joker",
}

MIN_NORMAL_RANK = 3
MAX_NORMAL_RANK = 15
JOKER_RANK = 16


@dataclass(frozen=True, slots=True)
class Card:
    suit: Suit
    rank: int
    joker_id: int = 0

    @property
    def is_joker(self) -> bool:
        return self.suit == Suit.JOKER

    @property
    def is_spade_3(self) -> bool:
        return self.suit == Suit.SPADE and self.rank == 3

    @property
    def is_diamond_3(self) -> bool:
        return self.suit == Suit.DIAMOND and self.rank == 3

    @property
    def is_eight(self) -> bool:
        return (not self.is_joker) and self.rank == 8

    @property
    def label(self) -> str:
        return RANK_LABELS[self.rank]

    @property
    def solitaire_rank(self) -> int:
        """Return standard A=1, 2=2, ..., K=13 rank for Solitaire & Blackjack (0 for Joker)."""
        if self.is_joker:
            return 0
        if self.rank == 14:  # Ace
            return 1
        if self.rank == 15:  # Two
            return 2
        return self.rank

    def strength(self, is_revolution: bool = False) -> int:
        """Return comparable Daifugo strength (3..16). Joker is always 16."""
        if self.is_joker:
            return JOKER_RANK
        if is_revolution:
            return (MIN_NORMAL_RANK + MAX_NORMAL_RANK) - self.rank  # 18 - rank
        return self.rank

    def short_name(self) -> str:
        if self.is_joker:
            return "JOKER"
        return f"{self.suit.symbol}{self.label}"


def create_deck(joker_count: int = 2, rng: random.Random | None = None) -> list[Card]:
    """Create and shuffle a standard deck (52 cards + 0..2 Jokers)."""
    deck: list[Card] = [
        Card(suit=suit, rank=rank)
        for suit in (Suit.SPADE, Suit.HEART, Suit.DIAMOND, Suit.CLUB)
        for rank in range(MIN_NORMAL_RANK, MAX_NORMAL_RANK + 1)
    ]
    for j in range(max(0, min(2, joker_count))):
        deck.append(Card(suit=Suit.JOKER, rank=JOKER_RANK, joker_id=j))
    shuffler = rng if rng is not None else random
    shuffler.shuffle(deck)
    return deck


def sort_hand(
    hand: list[Card],
    is_revolution: bool = False,
    by_suit: bool = False,
) -> list[Card]:
    """Return a newly sorted copy of a player's hand."""
    if by_suit:
        return sorted(
            hand,
            key=lambda c: (
                int(c.suit),
                c.strength(is_revolution),
                c.joker_id,
            ),
        )
    return sorted(
        hand,
        key=lambda c: (
            c.strength(is_revolution),
            int(c.suit),
            c.joker_id,
        ),
    )
