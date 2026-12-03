"""Blackjack (21) state machine: 6-deck shoe, betting, hit, stand, double, split, dealer AI."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum

from core.cards import Card, create_deck


class BJPhase(Enum):
    BETTING = "betting"
    PLAYER_TURN = "player_turn"
    DEALER_TURN = "dealer_turn"
    SETTLED = "settled"


def card_bj_value(card: Card) -> int:
    sr = card.solitaire_rank
    if sr == 1:
        return 11
    return min(10, sr)


def hand_score(cards: list[Card]) -> tuple[int, bool]:
    total = 0
    aces = 0
    for c in cards:
        val = card_bj_value(c)
        total += val
        if val == 11:
            aces += 1
    while total > 21 and aces > 0:
        total -= 10
        aces -= 1
    is_soft = aces > 0 and total <= 21
    return total, is_soft


@dataclass
class BJHand:
    cards: list[Card] = field(default_factory=list)
    bet: int = 0
    from_split: bool = False
    doubled: bool = False
    stood: bool = False
    outcome: str = ""
    payout: int = 0
    net: int = 0

    @property
    def total(self) -> int:
        return hand_score(self.cards)[0]

    @property
    def is_soft(self) -> bool:
        return hand_score(self.cards)[1]

    @property
    def is_bust(self) -> bool:
        return self.total > 21

    @property
    def is_natural_blackjack(self) -> bool:
        return (not self.from_split) and len(self.cards) == 2 and self.total == 21


@dataclass
class BJEvent:
    kind: str
    target: str = ""
    card: Card | None = None
    text: str = ""


class BlackjackGame:
    """Manages a casino Blackjack table (6-deck shoe, chips, split, double down)."""

    NUM_DECKS = 6
    RESHUFFLE_THRESHOLD = 52
    INITIAL_CHIPS = 1000
    CHIP_DENOMS = (10, 25, 50, 100, 500)

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng if rng is not None else random.Random()
        self.shoe: list[Card] = []
        self.chips: int = self.INITIAL_CHIPS
        self.current_bet: int = 0
        self.last_bet: int = 50
        self.phase: BJPhase = BJPhase.BETTING

        self.dealer_cards: list[Card] = []
        self.dealer_hole_revealed: bool = False
        self.player_hands: list[BJHand] = []
        self.active_hand_index: int = 0

        self.wins: int = 0
        self.losses: int = 0
        self.pushes: int = 0
        self.streak: int = 0
        self.banner_text: str = ""

        self.events: list[BJEvent] = []
        self._build_shoe()

    def pop_events(self) -> list[BJEvent]:
        evs = list(self.events)
        self.events.clear()
        return evs

    def _build_shoe(self) -> None:
        self.shoe.clear()
        for _ in range(self.NUM_DECKS):
            self.shoe.extend(create_deck(joker_count=0, rng=self.rng))
        self.rng.shuffle(self.shoe)

    def _draw_card(self) -> Card:
        if len(self.shoe) == 0:
            self._build_shoe()
            self.events.append(BJEvent(kind="shuffle", text="シューをシャッフルしました"))
        return self.shoe.pop()

    def add_bet(self, amount: int) -> bool:
        if self.phase != BJPhase.BETTING or amount <= 0 or self.chips < amount:
            return False
        self.chips -= amount
        self.current_bet += amount
        return True

    def clear_bet(self) -> bool:
        if self.phase != BJPhase.BETTING or self.current_bet == 0:
            return False
        self.chips += self.current_bet
        self.current_bet = 0
        return True

    def all_in(self) -> bool:
        if self.phase != BJPhase.BETTING or self.chips <= 0:
            return False
        self.current_bet += self.chips
        self.chips = 0
        return True

    def refill_chips(self) -> bool:
        if self.phase != BJPhase.BETTING or (self.chips + self.current_bet > 0):
            return False
        self.chips = self.INITIAL_CHIPS
        self.banner_text = f"チップを {self.INITIAL_CHIPS} 補充しました"
        return True

    def apply_rebet(self) -> bool:
        if self.phase != BJPhase.BETTING:
            return False
        self.clear_bet()
        target = min(max(10, self.last_bet), self.chips)
        if target <= 0:
            return False
        return self.add_bet(target)

    def start_new_hand_betting(self) -> None:
        self.phase = BJPhase.BETTING
        self.dealer_cards.clear()
        self.dealer_hole_revealed = False
        self.player_hands.clear()
        self.active_hand_index = 0
        self.current_bet = 0
        self.banner_text = ""

    def deal(self) -> tuple[bool, str]:
        if self.phase != BJPhase.BETTING:
            return False, "ベット中ではありません"
        if self.current_bet <= 0:
            return False, "チップを賭けてください"

        if len(self.shoe) < self.RESHUFFLE_THRESHOLD:
            self._build_shoe()
            self.events.append(BJEvent(kind="shuffle", text="シューをシャッフルしました"))

        self.last_bet = self.current_bet
        hand = BJHand(bet=self.current_bet)
        self.current_bet = 0
        self.player_hands = [hand]
        self.active_hand_index = 0
        self.dealer_cards = []
        self.dealer_hole_revealed = False
        self.banner_text = ""

        c1 = self._draw_card()
        hand.cards.append(c1)
        self.events.append(BJEvent(kind="deal", target="hand_0", card=c1))

        d1 = self._draw_card()
        self.dealer_cards.append(d1)
        self.events.append(BJEvent(kind="deal", target="dealer", card=d1))

        c2 = self._draw_card()
        hand.cards.append(c2)
        self.events.append(BJEvent(kind="deal", target="hand_0", card=c2))

        d2 = self._draw_card()
        self.dealer_cards.append(d2)
        self.events.append(BJEvent(kind="deal", target="dealer", card=d2))

        dealer_bj = len(self.dealer_cards) == 2 and hand_score(self.dealer_cards)[0] == 21
        if hand.is_natural_blackjack or dealer_bj:
            self.dealer_hole_revealed = True
            self._settle_all_hands()
            return True, ""

        self.phase = BJPhase.PLAYER_TURN
        return True, ""

    @property
    def active_hand(self) -> BJHand | None:
        if 0 <= self.active_hand_index < len(self.player_hands):
            return self.player_hands[self.active_hand_index]
        return None

    def can_hit(self) -> bool:
        h = self.active_hand
        return (
            self.phase == BJPhase.PLAYER_TURN
            and h is not None
            and not h.stood
            and not h.is_bust
            and h.total < 21
        )

    def can_stand(self) -> bool:
        h = self.active_hand
        return self.phase == BJPhase.PLAYER_TURN and h is not None and not h.stood

    def can_double(self) -> bool:
        h = self.active_hand
        return (
            self.phase == BJPhase.PLAYER_TURN
            and h is not None
            and len(h.cards) == 2
            and not h.doubled
            and self.chips >= h.bet
        )

    def can_split(self) -> bool:
        h = self.active_hand
        return (
            self.phase == BJPhase.PLAYER_TURN
            and len(self.player_hands) == 1
            and h is not None
            and len(h.cards) == 2
            and card_bj_value(h.cards[0]) == card_bj_value(h.cards[1])
            and self.chips >= h.bet
        )

    def hit(self) -> bool:
        if not self.can_hit():
            return False
        h = self.active_hand
        assert h is not None
        card = self._draw_card()
        h.cards.append(card)
        self.events.append(BJEvent(kind="deal", target=f"hand_{self.active_hand_index}", card=card))
        if h.is_bust:
            h.stood = True
            self.events.append(BJEvent(kind="bust", target=f"hand_{self.active_hand_index}", text="バースト!"))
            self._advance_hand_or_dealer()
        elif h.total == 21:
            h.stood = True
            self._advance_hand_or_dealer()
        return True

    def stand(self) -> bool:
        if not self.can_stand():
            return False
        h = self.active_hand
        assert h is not None
        h.stood = True
        self._advance_hand_or_dealer()
        return True

    def double_down(self) -> bool:
        if not self.can_double():
            return False
        h = self.active_hand
        assert h is not None
        self.chips -= h.bet
        h.bet *= 2
        h.doubled = True
        card = self._draw_card()
        h.cards.append(card)
        self.events.append(BJEvent(kind="deal", target=f"hand_{self.active_hand_index}", card=card))
        h.stood = True
        if h.is_bust:
            self.events.append(BJEvent(kind="bust", target=f"hand_{self.active_hand_index}", text="バースト!"))
        self._advance_hand_or_dealer()
        return True

    def split(self) -> bool:
        if not self.can_split():
            return False
        h0 = self.player_hands[0]
        self.chips -= h0.bet
        second_card = h0.cards.pop()
        h0.from_split = True

        h1 = BJHand(cards=[second_card], bet=h0.bet, from_split=True)
        self.player_hands.append(h1)

        c0 = self._draw_card()
        h0.cards.append(c0)
        self.events.append(BJEvent(kind="deal", target="hand_0", card=c0))

        c1 = self._draw_card()
        h1.cards.append(c1)
        self.events.append(BJEvent(kind="deal", target="hand_1", card=c1))

        if h0.total == 21:
            h0.stood = True
            self._advance_hand_or_dealer()
        return True

    def _advance_hand_or_dealer(self) -> None:
        while self.active_hand_index + 1 < len(self.player_hands):
            self.active_hand_index += 1
            h = self.player_hands[self.active_hand_index]
            if h.total == 21:
                h.stood = True
                continue
            return

        self.phase = BJPhase.DEALER_TURN
        self.dealer_hole_revealed = True
        if all(h.is_bust for h in self.player_hands):
            self._settle_all_hands()

    def dealer_total(self) -> tuple[int, bool]:
        if self.dealer_hole_revealed:
            return hand_score(self.dealer_cards)
        if not self.dealer_cards:
            return 0, False
        return hand_score([self.dealer_cards[0]])

    def step_dealer(self) -> bool:
        if self.phase != BJPhase.DEALER_TURN:
            return False
        self.dealer_hole_revealed = True
        total, _ = hand_score(self.dealer_cards)
        if total < 17:
            card = self._draw_card()
            self.dealer_cards.append(card)
            self.events.append(BJEvent(kind="deal", target="dealer", card=card))
            return True

        self._settle_all_hands()
        return False

    def _settle_all_hands(self) -> None:
        self.dealer_hole_revealed = True
        d_total, _ = hand_score(self.dealer_cards)
        dealer_bj = len(self.dealer_cards) == 2 and d_total == 21
        dealer_bust = d_total > 21

        any_win = False
        any_loss = False
        any_bj = False

        for h in self.player_hands:
            if h.is_bust:
                h.outcome = "bust"
                h.payout = 0
                h.net = -h.bet
                self.losses += 1
                any_loss = True
            elif h.is_natural_blackjack and not dealer_bj:
                h.outcome = "blackjack"
                win_profit = (h.bet * 3) // 2
                h.payout = h.bet + win_profit
                h.net = win_profit
                self.chips += h.payout
                self.wins += 1
                any_win = True
                any_bj = True
            elif dealer_bj and not h.is_natural_blackjack:
                h.outcome = "lose"
                h.payout = 0
                h.net = -h.bet
                self.losses += 1
                any_loss = True
            elif dealer_bust or h.total > d_total:
                h.outcome = "win"
                h.payout = h.bet * 2
                h.net = h.bet
                self.chips += h.payout
                self.wins += 1
                any_win = True
            elif h.total == d_total:
                h.outcome = "push"
                h.payout = h.bet
                h.net = 0
                self.chips += h.payout
                self.pushes += 1
            else:
                h.outcome = "lose"
                h.payout = 0
                h.net = -h.bet
                self.losses += 1
                any_loss = True

        if any_win and not any_loss:
            self.streak += 1
        elif any_loss and not any_win:
            self.streak = 0

        self.phase = BJPhase.SETTLED
        if any_bj:
            self.banner_text = "BLACKJACK! (1.5倍配当)"
            self.events.append(BJEvent(kind="blackjack", text=self.banner_text))
        elif any_win and not any_loss:
            self.banner_text = "ディーラーバースト！ あなたの勝ち！" if dealer_bust else "あなたの勝ち！"
            self.events.append(BJEvent(kind="win", text=self.banner_text))
        elif any_loss and not any_win:
            self.banner_text = "ディーラーの勝ち"
            self.events.append(BJEvent(kind="lose", text=self.banner_text))
        else:
            self.banner_text = "引き分け (PUSH)"
            self.events.append(BJEvent(kind="push", text=self.banner_text))
