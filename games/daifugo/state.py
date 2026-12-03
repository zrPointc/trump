"""Core Daifugo match and round state machine."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum, IntEnum

from core.cards import Card, Suit, create_deck, sort_hand
from games.daifugo.ai import (
    choose_ai_play,
    choose_strongest_cards,
    choose_weakest_cards_for_ai,
)
from games.daifugo.rules import (
    Play,
    RulesConfig,
    compute_next_suit_lock,
    evaluate_selection,
    is_foul_finish,
    recompute_play_strength,
)


class RankTitle(IntEnum):
    DAIFUGO = 0
    FUGO = 1
    HINMIN = 2
    DAIHINMIN = 3
    NONE = -1

    @property
    def label(self) -> str:
        return {
            RankTitle.DAIFUGO: "大富豪",
            RankTitle.FUGO: "富豪",
            RankTitle.HINMIN: "貧民",
            RankTitle.DAIHINMIN: "大貧民",
            RankTitle.NONE: "平民",
        }[self]

    @property
    def points(self) -> int:
        return {
            RankTitle.DAIFUGO: 3,
            RankTitle.FUGO: 2,
            RankTitle.HINMIN: 1,
            RankTitle.DAIHINMIN: 0,
            RankTitle.NONE: 0,
        }[self]


class Phase(Enum):
    TITLE = "title"
    EXCHANGE = "exchange"
    PLAYING = "playing"
    ROUND_OVER = "round_over"


@dataclass
class GameEvent:
    kind: str
    player_index: int = -1
    cards: tuple[Card, ...] = ()
    text: str = ""
    color: tuple[int, int, int] = (255, 220, 100)


@dataclass
class Player:
    index: int
    name: str
    is_human: bool
    hand: list[Card] = field(default_factory=list)
    prev_rank: RankTitle = RankTitle.NONE
    new_rank: RankTitle | None = None
    passed: bool = False
    finished: bool = False
    foul_finished: bool = False
    total_points: int = 0
    last_action: str = ""


@dataclass
class ExchangeSummary:
    human_role: RankTitle
    need_to_give: int
    received_from_name: str
    received_cards: list[Card]
    auto_gave_to_name: str
    auto_gave_cards: list[Card]
    waiting_for_human: bool


class DaifugoGame:
    """Manages full multi-round Daifugo gameplay."""

    def __init__(
        self,
        rules: RulesConfig | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self.rules = rules if rules is not None else RulesConfig()
        self.rng = rng if rng is not None else random.Random()
        self.phase: Phase = Phase.TITLE
        self.round_number: int = 0
        self.players: list[Player] = [
            Player(index=0, name="あなた", is_human=True),
            Player(index=1, name="CPU 1", is_human=False),
            Player(index=2, name="CPU 2", is_human=False),
            Player(index=3, name="CPU 3", is_human=False),
        ]

        self.table_history: list[Play] = []
        self.table_play: Play | None = None
        self.last_player_index: int | None = None
        self.current_turn: int = 0
        self.is_revolution: bool = False
        self.locked_suits: frozenset[Suit] = frozenset()
        self.sort_by_suit: bool = False

        self._next_top_rank: int = 0
        self._next_bottom_rank: int = 3
        self._miyako_ochi_checked: bool = False

        self.exchange_summary: ExchangeSummary | None = None
        self._pending_exchange_partner: int | None = None

        self.events: list[GameEvent] = []

    def pop_events(self) -> list[GameEvent]:
        ev = list(self.events)
        self.events.clear()
        return ev

    def emit(
        self,
        kind: str,
        player_index: int = -1,
        cards: tuple[Card, ...] = (),
        text: str = "",
        color: tuple[int, int, int] = (255, 220, 100),
    ) -> None:
        self.events.append(
            GameEvent(
                kind=kind,
                player_index=player_index,
                cards=cards,
                text=text,
                color=color,
            )
        )

    def reset_match(self) -> None:
        self.round_number = 0
        for p in self.players:
            p.prev_rank = RankTitle.NONE
            p.new_rank = None
            p.total_points = 0
            p.hand.clear()
            p.last_action = ""
        self.start_new_round()

    def start_new_round(self) -> None:
        self.round_number += 1
        self.table_history.clear()
        self.table_play = None
        self.last_player_index = None
        self.is_revolution = False
        self.locked_suits = frozenset()
        self._next_top_rank = 0
        self._next_bottom_rank = 3
        self._miyako_ochi_checked = False
        self.exchange_summary = None
        self._pending_exchange_partner = None

        for p in self.players:
            if p.new_rank is not None:
                p.prev_rank = p.new_rank
            p.new_rank = None
            p.hand.clear()
            p.passed = False
            p.finished = False
            p.foul_finished = False
            p.last_action = ""

        deck = create_deck(self.rules.joker_count, rng=self.rng)
        start_deal = self._find_player_by_prev_rank(RankTitle.DAIHINMIN)
        if start_deal is None:
            start_deal = self.rng.randrange(4)

        for i, card in enumerate(deck):
            self.players[(start_deal + i) % 4].hand.append(card)

        self._resort_all_hands()

        if self.round_number >= 2 and all(
            p.prev_rank != RankTitle.NONE for p in self.players
        ):
            self._begin_card_exchange()
        else:
            self._begin_playing_phase()

    def _find_player_by_prev_rank(self, rank: RankTitle) -> int | None:
        for p in self.players:
            if p.prev_rank == rank:
                return p.index
        return None

    def _resort_all_hands(self) -> None:
        for p in self.players:
            by_suit = self.sort_by_suit if p.is_human else False
            p.hand = sort_hand(p.hand, self.is_revolution, by_suit=by_suit)

    def toggle_human_sort(self) -> None:
        self.sort_by_suit = not self.sort_by_suit
        self.players[0].hand = sort_hand(
            self.players[0].hand,
            self.is_revolution,
            by_suit=self.sort_by_suit,
        )

    def _begin_card_exchange(self) -> None:
        daifugo_idx = self._find_player_by_prev_rank(RankTitle.DAIFUGO)
        fugo_idx = self._find_player_by_prev_rank(RankTitle.FUGO)
        hinmin_idx = self._find_player_by_prev_rank(RankTitle.HINMIN)
        daihinmin_idx = self._find_player_by_prev_rank(RankTitle.DAIHINMIN)
        assert (
            daifugo_idx is not None
            and fugo_idx is not None
            and hinmin_idx is not None
            and daihinmin_idx is not None
        )

        daihinmin_gives = choose_strongest_cards(self.players[daihinmin_idx].hand, 2)
        for c in daihinmin_gives:
            self.players[daihinmin_idx].hand.remove(c)
            self.players[daifugo_idx].hand.append(c)

        hinmin_gives = choose_strongest_cards(self.players[hinmin_idx].hand, 1)
        for c in hinmin_gives:
            self.players[hinmin_idx].hand.remove(c)
            self.players[fugo_idx].hand.append(c)

        daifugo_gives: list[Card] = []
        fugo_gives: list[Card] = []

        if not self.players[daifugo_idx].is_human:
            daifugo_gives = choose_weakest_cards_for_ai(self.players[daifugo_idx].hand, 2)
            for c in daifugo_gives:
                self.players[daifugo_idx].hand.remove(c)
                self.players[daihinmin_idx].hand.append(c)

        if not self.players[fugo_idx].is_human:
            fugo_gives = choose_weakest_cards_for_ai(self.players[fugo_idx].hand, 1)
            for c in fugo_gives:
                self.players[fugo_idx].hand.remove(c)
                self.players[hinmin_idx].hand.append(c)

        self._resort_all_hands()

        human = self.players[0]
        if human.prev_rank == RankTitle.DAIFUGO:
            self._pending_exchange_partner = daihinmin_idx
            self.exchange_summary = ExchangeSummary(
                human_role=RankTitle.DAIFUGO,
                need_to_give=2,
                received_from_name=self.players[daihinmin_idx].name,
                received_cards=daihinmin_gives,
                auto_gave_to_name="",
                auto_gave_cards=[],
                waiting_for_human=True,
            )
        elif human.prev_rank == RankTitle.FUGO:
            self._pending_exchange_partner = hinmin_idx
            self.exchange_summary = ExchangeSummary(
                human_role=RankTitle.FUGO,
                need_to_give=1,
                received_from_name=self.players[hinmin_idx].name,
                received_cards=hinmin_gives,
                auto_gave_to_name="",
                auto_gave_cards=[],
                waiting_for_human=True,
            )
        elif human.prev_rank == RankTitle.HINMIN:
            self.exchange_summary = ExchangeSummary(
                human_role=RankTitle.HINMIN,
                need_to_give=0,
                received_from_name=self.players[fugo_idx].name,
                received_cards=fugo_gives,
                auto_gave_to_name=self.players[fugo_idx].name,
                auto_gave_cards=hinmin_gives,
                waiting_for_human=False,
            )
        else:
            self.exchange_summary = ExchangeSummary(
                human_role=RankTitle.DAIHINMIN,
                need_to_give=0,
                received_from_name=self.players[daifugo_idx].name,
                received_cards=daifugo_gives,
                auto_gave_to_name=self.players[daifugo_idx].name,
                auto_gave_cards=daihinmin_gives,
                waiting_for_human=False,
            )

        self.phase = Phase.EXCHANGE
        self.emit("exchange", text="カード交換")

    def complete_human_exchange(self, chosen_cards: list[Card]) -> tuple[bool, str]:
        if self.phase != Phase.EXCHANGE or self.exchange_summary is None:
            return False, "交換フェーズではありません"

        summary = self.exchange_summary
        if summary.waiting_for_human:
            if len(chosen_cards) != summary.need_to_give:
                return False, f"不要なカードを {summary.need_to_give} 枚選んでください"
            human = self.players[0]
            assert self._pending_exchange_partner is not None
            partner = self.players[self._pending_exchange_partner]
            for c in chosen_cards:
                if c not in human.hand:
                    return False, "選択したカードが手札にありません"
            for c in chosen_cards:
                human.hand.remove(c)
                partner.hand.append(c)
            self._resort_all_hands()

        self.exchange_summary = None
        self._pending_exchange_partner = None
        self._begin_playing_phase()
        return True, ""

    def _begin_playing_phase(self) -> None:
        self.phase = Phase.PLAYING
        starter = self._find_player_by_prev_rank(RankTitle.DAIHINMIN)
        if starter is None:
            starter = 0
            for p in self.players:
                if any(c.is_diamond_3 for c in p.hand):
                    starter = p.index
                    break
        self.current_turn = starter
        starter_name = self.players[starter].name
        if self.round_number == 1:
            self.emit("banner", text=f"♦3を持つ {starter_name} からスタート！", color=(130, 235, 180))
        else:
            self.emit("banner", text=f"大貧民 {starter_name} からスタート！", color=(130, 235, 180))

    def active_players(self) -> list[Player]:
        return [p for p in self.players if not p.finished]

    def can_pass(self, player_index: int) -> bool:
        if self.phase != Phase.PLAYING or self.current_turn != player_index:
            return False
        return self.table_play is not None

    def preview_human_selection(self, selected: list[Card]) -> tuple[Play | None, str, bool, str]:
        if self.phase != Phase.PLAYING or self.current_turn != 0:
            return None, "", False, ""
        play, reason = evaluate_selection(
            selected,
            self.table_play,
            self.is_revolution,
            self.locked_suits,
            self.rules,
        )
        if play is None:
            return None, reason, False, ""
        rem = len(self.players[0].hand) - play.count
        foul, foul_reason = is_foul_finish(play, rem, self.is_revolution, self.rules)
        return play, play.description(), foul, foul_reason

    def submit_play(self, player_index: int, selected_cards: list[Card]) -> tuple[bool, str]:
        if self.phase != Phase.PLAYING:
            return False, "プレイ中ではありません"
        if player_index != self.current_turn:
            return False, "自分のターンではありません"

        player = self.players[player_index]
        for c in selected_cards:
            if c not in player.hand:
                return False, "手札にないカードが含まれています"

        play, reason = evaluate_selection(
            selected_cards,
            self.table_play,
            self.is_revolution,
            self.locked_suits,
            self.rules,
        )
        if play is None:
            return False, reason

        for c in play.cards:
            player.hand.remove(c)

        prev_table = self.table_play
        prev_lock = self.locked_suits

        rev_triggered = play.is_revolution_trigger
        if rev_triggered:
            self.is_revolution = not self.is_revolution
            play = recompute_play_strength(play, self.is_revolution)
            self._resort_all_hands()
            rev_text = "革命発動！" if self.is_revolution else "革命返し！"
            self.emit("banner", player_index=player_index, text=rev_text, color=(255, 95, 95))

        new_lock = compute_next_suit_lock(prev_table, play, prev_lock, self.rules)
        if new_lock and not prev_lock and not play.is_eight_giri and not play.is_spade3_return:
            suits_str = "".join(s.symbol for s in sorted(new_lock))
            self.emit("banner", player_index=player_index, text=f"縛り発動！ ({suits_str})", color=(110, 200, 255))

        self.table_play = play
        self.table_history.append(play)
        self.last_player_index = player_index
        self.locked_suits = new_lock
        player.passed = False
        player.last_action = play.description()

        self.emit("play", player_index=player_index, cards=play.cards, text=play.description())

        if len(player.hand) == 0:
            pre_rev = self.is_revolution ^ rev_triggered
            foul, foul_reason = is_foul_finish(play, 0, pre_rev, self.rules)
            self._finish_player(player, foul=foul, foul_reason=foul_reason)

        if self._check_round_end():
            return True, ""

        if play.is_spade3_return:
            self.emit("banner", player_index=player_index, text="スペ3返し！ 場が流れます", color=(255, 215, 70))
            self._clear_table_and_set_lead(player_index)
            return True, ""

        if play.is_eight_giri:
            self.emit("banner", player_index=player_index, text="8切り！ 場が流れます", color=(255, 195, 70))
            self._clear_table_and_set_lead(player_index)
            return True, ""

        self._advance_turn()
        return True, ""

    def submit_pass(self, player_index: int) -> tuple[bool, str]:
        if not self.can_pass(player_index):
            return False, "今はパスできません"

        player = self.players[player_index]
        player.passed = True
        player.last_action = "パス"
        self.emit("pass", player_index=player_index, text="パス")

        self._advance_turn()
        return True, ""

    def step_cpu_turn(self) -> bool:
        if self.phase != Phase.PLAYING:
            return False
        player = self.players[self.current_turn]
        if player.is_human or player.finished:
            return False

        opp_counts = [
            len(p.hand)
            for p in self.players
            if p.index != player.index and not p.finished
        ]
        min_opp = min(opp_counts) if opp_counts else 10

        chosen = choose_ai_play(
            hand=player.hand,
            table_play=self.table_play,
            is_revolution=self.is_revolution,
            locked_suits=self.locked_suits,
            rules=self.rules,
            min_opponent_cards=min_opp,
            rng=self.rng,
        )
        if chosen is None:
            if self.can_pass(player.index):
                self.submit_pass(player.index)
            else:
                self.submit_play(player.index, [player.hand[0]])
        else:
            self.submit_play(player.index, list(chosen.cards))
        return True

    def _finish_player(
        self,
        player: Player,
        foul: bool = False,
        foul_reason: str = "",
        miyako_ochi: bool = False,
    ) -> None:
        player.finished = True
        player.passed = False

        if foul or miyako_ochi:
            player.foul_finished = foul
            assigned = RankTitle(self._next_bottom_rank)
            self._next_bottom_rank -= 1
            player.new_rank = assigned
            if miyako_ochi:
                player.hand.clear()
                player.last_action = "都落ち！"
                self.emit(
                    "banner",
                    player_index=player.index,
                    text=f"都落ち！ {player.name} → {assigned.label}",
                    color=(255, 110, 140),
                )
            else:
                player.last_action = f"反則上がり ({foul_reason})"
                self.emit(
                    "banner",
                    player_index=player.index,
                    text=f"反則上がり！ {player.name} ({foul_reason})",
                    color=(255, 95, 95),
                )
            self.emit("finish", player_index=player.index, text=assigned.label)
            return

        assigned = RankTitle(self._next_top_rank)
        self._next_top_rank += 1
        player.new_rank = assigned
        player.last_action = f"{assigned.label} 上がり！"
        self.emit(
            "banner",
            player_index=player.index,
            text=f"{player.name} 上がり！ ({assigned.label})",
            color=(120, 245, 165),
        )
        self.emit("finish", player_index=player.index, text=assigned.label)

        if (
            self.rules.miyako_ochi
            and not self._miyako_ochi_checked
            and assigned == RankTitle.DAIFUGO
        ):
            self._miyako_ochi_checked = True
            prev_df_idx = self._find_player_by_prev_rank(RankTitle.DAIFUGO)
            if (
                prev_df_idx is not None
                and prev_df_idx != player.index
                and not self.players[prev_df_idx].finished
            ):
                self._finish_player(self.players[prev_df_idx], miyako_ochi=True)

    def _check_round_end(self) -> bool:
        remaining = self.active_players()
        if len(remaining) <= 1:
            if len(remaining) == 1:
                last_p = remaining[0]
                last_p.finished = True
                last_p.new_rank = RankTitle(self._next_top_rank)
                self._next_top_rank += 1
                last_p.last_action = last_p.new_rank.label

            for p in self.players:
                if p.new_rank is not None:
                    p.total_points += p.new_rank.points

            self.phase = Phase.ROUND_OVER
            self.emit("round_over", text=f"第 {self.round_number} 戦 終了！")
            return True
        return False

    def _clear_table_and_set_lead(self, preferred_lead: int) -> None:
        self.table_play = None
        self.table_history.clear()
        self.locked_suits = frozenset()
        for p in self.players:
            p.passed = False
            if not p.finished and p.last_action == "パス":
                p.last_action = ""
        self.emit("clear", text="場が流れました")

        if not self.players[preferred_lead].finished:
            self.current_turn = preferred_lead
        else:
            self.current_turn = self._next_active_player(preferred_lead)

    def _next_active_player(self, after_index: int) -> int:
        for offset in range(1, 5):
            idx = (after_index + offset) % 4
            if not self.players[idx].finished:
                return idx
        return after_index

    def _advance_turn(self) -> None:
        if self._check_round_end():
            return

        for offset in range(1, 5):
            idx = (self.current_turn + offset) % 4
            p = self.players[idx]
            if p.finished:
                continue

            if idx == self.last_player_index:
                self._clear_table_and_set_lead(idx)
                return

            if not p.passed:
                self.current_turn = idx
                return

        lead_from = self.last_player_index if self.last_player_index is not None else self.current_turn
        self._clear_table_and_set_lead(lead_from)
