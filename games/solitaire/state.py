"""Klondike Solitaire game state, rules, undo stack, hint engine, and auto-complete."""

from __future__ import annotations

import random
from dataclasses import dataclass

from core.cards import Card, create_deck


@dataclass
class SolitaireCard:
    card: Card
    face_up: bool = False


@dataclass(frozen=True)
class MoveHint:
    source_kind: str
    source_index: int
    card_index: int
    dest_kind: str
    dest_index: int
    description: str


@dataclass
class _Snapshot:
    stock: list[Card]
    waste: list[Card]
    foundations: list[list[Card]]
    tableau: list[list[tuple[Card, bool]]]
    score: int
    moves: int


class SolitaireGame:
    """Full Klondike Solitaire state machine."""

    def __init__(
        self,
        draw_count: int = 1,
        rng: random.Random | None = None,
    ) -> None:
        self.draw_count: int = 1 if draw_count not in (1, 3) else draw_count
        self.rng: random.Random = rng if rng is not None else random.Random()

        self.stock: list[Card] = []
        self.waste: list[Card] = []
        self.foundations: list[list[Card]] = [[] for _ in range(4)]
        self.tableau: list[list[SolitaireCard]] = [[] for _ in range(7)]

        self.score: int = 0
        self.moves: int = 0
        self.elapsed_seconds: float = 0.0
        self.won: bool = False
        self.auto_completing: bool = False

        self._undo_stack: list[_Snapshot] = []
        self.new_game()

    def new_game(self, draw_count: int | None = None) -> None:
        if draw_count in (1, 3):
            self.draw_count = draw_count
        deck = create_deck(joker_count=0, rng=self.rng)

        self.stock = []
        self.waste = []
        self.foundations = [[] for _ in range(4)]
        self.tableau = [[] for _ in range(7)]
        self.score = 0
        self.moves = 0
        self.elapsed_seconds = 0.0
        self.won = False
        self.auto_completing = False
        self._undo_stack.clear()

        idx = 0
        for col in range(7):
            for row in range(col + 1):
                card = deck[idx]
                idx += 1
                self.tableau[col].append(SolitaireCard(card=card, face_up=(row == col)))

        self.stock = deck[idx:]

    def _save_snapshot(self) -> None:
        self._undo_stack.append(
            _Snapshot(
                stock=list(self.stock),
                waste=list(self.waste),
                foundations=[list(f) for f in self.foundations],
                tableau=[[(sc.card, sc.face_up) for sc in col] for col in self.tableau],
                score=self.score,
                moves=self.moves,
            )
        )
        if len(self._undo_stack) > 300:
            self._undo_stack.pop(0)

    def can_undo(self) -> bool:
        return len(self._undo_stack) > 0 and not self.won

    def undo(self) -> bool:
        if not self.can_undo():
            return False
        snap = self._undo_stack.pop()
        self.stock = snap.stock
        self.waste = snap.waste
        self.foundations = snap.foundations
        self.tableau = [
            [SolitaireCard(card=c, face_up=up) for c, up in col]
            for col in snap.tableau
        ]
        self.score = snap.score
        self.moves = snap.moves
        self.won = False
        self.auto_completing = False
        return True

    def can_place_on_foundation(self, card: Card, foundation_idx: int) -> bool:
        if not (0 <= foundation_idx < 4):
            return False
        pile = self.foundations[foundation_idx]
        if not pile:
            return card.solitaire_rank == 1
        top = pile[-1]
        return card.suit == top.suit and card.solitaire_rank == top.solitaire_rank + 1

    def can_place_on_tableau(self, moving_top_card: Card, col_idx: int) -> bool:
        if not (0 <= col_idx < 7):
            return False
        col = self.tableau[col_idx]
        if not col:
            return moving_top_card.solitaire_rank == 13
        target_top = col[-1]
        if not target_top.face_up:
            return False
        different_color = moving_top_card.suit.is_red != target_top.card.suit.is_red
        descending = moving_top_card.solitaire_rank == target_top.card.solitaire_rank - 1
        return different_color and descending

    def find_valid_foundation(self, card: Card) -> int | None:
        for i, pile in enumerate(self.foundations):
            if pile and self.can_place_on_foundation(card, i):
                return i
        for i, pile in enumerate(self.foundations):
            if not pile and self.can_place_on_foundation(card, i):
                return i
        return None

    def _reveal_top_if_needed(self, col_idx: int) -> bool:
        col = self.tableau[col_idx]
        if col and not col[-1].face_up:
            col[-1].face_up = True
            self.score += 5
            return True
        return False

    def _check_victory(self) -> None:
        if all(len(f) == 13 for f in self.foundations):
            self.won = True
            self.auto_completing = False

    def draw_from_stock(self) -> bool:
        if self.won or (not self.stock and not self.waste):
            return False

        self._save_snapshot()
        if self.stock:
            count = min(self.draw_count, len(self.stock))
            for _ in range(count):
                self.waste.append(self.stock.pop())
        else:
            self.stock = list(reversed(self.waste))
            self.waste.clear()
            if self.draw_count == 1:
                self.score = max(0, self.score - 20)

        self.moves += 1
        return True

    def move_waste_to_foundation(self, foundation_idx: int) -> bool:
        if self.won or not self.waste:
            return False
        card = self.waste[-1]
        if not self.can_place_on_foundation(card, foundation_idx):
            return False
        self._save_snapshot()
        self.foundations[foundation_idx].append(self.waste.pop())
        self.score += 10
        self.moves += 1
        self._check_victory()
        return True

    def move_waste_to_tableau(self, col_idx: int) -> bool:
        if self.won or not self.waste:
            return False
        card = self.waste[-1]
        if not self.can_place_on_tableau(card, col_idx):
            return False
        self._save_snapshot()
        self.tableau[col_idx].append(SolitaireCard(card=self.waste.pop(), face_up=True))
        self.score += 5
        self.moves += 1
        return True

    def move_tableau_to_foundation(self, col_idx: int, foundation_idx: int) -> bool:
        if self.won or not (0 <= col_idx < 7):
            return False
        col = self.tableau[col_idx]
        if not col or not col[-1].face_up:
            return False
        card = col[-1].card
        if not self.can_place_on_foundation(card, foundation_idx):
            return False
        self._save_snapshot()
        col.pop()
        self.foundations[foundation_idx].append(card)
        self._reveal_top_if_needed(col_idx)
        self.score += 10
        self.moves += 1
        self._check_victory()
        return True

    def move_tableau_to_tableau(self, src_col: int, card_idx: int, dst_col: int) -> bool:
        if self.won or src_col == dst_col or not (0 <= src_col < 7 and 0 <= dst_col < 7):
            return False
        col = self.tableau[src_col]
        if not (0 <= card_idx < len(col)) or not col[card_idx].face_up:
            return False
        if not self.can_place_on_tableau(col[card_idx].card, dst_col):
            return False
        self._save_snapshot()
        moving_slice = col[card_idx:]
        del col[card_idx:]
        self.tableau[dst_col].extend(moving_slice)
        self._reveal_top_if_needed(src_col)
        self.moves += 1
        return True

    def move_foundation_to_tableau(self, foundation_idx: int, dst_col: int) -> bool:
        if self.won or not (0 <= foundation_idx < 4):
            return False
        pile = self.foundations[foundation_idx]
        if not pile:
            return False
        card = pile[-1]
        if not self.can_place_on_tableau(card, dst_col):
            return False
        self._save_snapshot()
        self.tableau[dst_col].append(SolitaireCard(card=pile.pop(), face_up=True))
        self.score = max(0, self.score - 15)
        self.moves += 1
        return True

    def try_smart_move_from_waste(self) -> tuple[bool, str]:
        if not self.waste:
            return False, ""
        card = self.waste[-1]
        f_idx = self.find_valid_foundation(card)
        if f_idx is not None and self.move_waste_to_foundation(f_idx):
            return True, "foundation"
        for col_idx in range(7):
            if self.move_waste_to_tableau(col_idx):
                return True, "tableau"
        return False, ""

    def try_smart_move_from_tableau(self, col_idx: int, card_idx: int) -> tuple[bool, str]:
        if not (0 <= col_idx < 7):
            return False, ""
        col = self.tableau[col_idx]
        if not (0 <= card_idx < len(col)) or not col[card_idx].face_up:
            return False, ""

        if card_idx == len(col) - 1:
            f_idx = self.find_valid_foundation(col[-1].card)
            if f_idx is not None and self.move_tableau_to_foundation(col_idx, f_idx):
                return True, "foundation"

        candidates = [
            dst
            for dst in range(7)
            if dst != col_idx and self.can_place_on_tableau(col[card_idx].card, dst)
        ]
        candidates.sort(key=lambda d: 0 if self.tableau[d] else 1)
        for dst in candidates:
            if self.move_tableau_to_tableau(col_idx, card_idx, dst):
                return True, "tableau"
        return False, ""

    def can_auto_complete(self) -> bool:
        if self.won or self.stock or self.waste:
            return False
        for col in self.tableau:
            if any(not sc.face_up for sc in col):
                return False
        return any(len(col) > 0 for col in self.tableau)

    def step_auto_complete(self) -> tuple[Card, int, int] | None:
        if self.won:
            self.auto_completing = False
            return None
        best: tuple[int, int, int, Card] | None = None
        for col_idx, col in enumerate(self.tableau):
            if not col or not col[-1].face_up:
                continue
            card = col[-1].card
            f_idx = self.find_valid_foundation(card)
            if f_idx is not None:
                if best is None or card.solitaire_rank < best[0]:
                    best = (card.solitaire_rank, col_idx, f_idx, card)
        if best is None:
            self.auto_completing = False
            return None
        _, col_idx, f_idx, card = best
        self.move_tableau_to_foundation(col_idx, f_idx)
        return card, col_idx, f_idx

    def get_hint(self) -> MoveHint | None:
        if self.won:
            return None

        for col_idx, col in enumerate(self.tableau):
            if col and col[-1].face_up:
                f_idx = self.find_valid_foundation(col[-1].card)
                if f_idx is not None:
                    return MoveHint(
                        source_kind="tableau",
                        source_index=col_idx,
                        card_index=len(col) - 1,
                        dest_kind="foundation",
                        dest_index=f_idx,
                        description=f"{col[-1].card.short_name()} を組札へ移動できます",
                    )

        if self.waste:
            f_idx = self.find_valid_foundation(self.waste[-1])
            if f_idx is not None:
                return MoveHint(
                    source_kind="waste",
                    source_index=0,
                    card_index=len(self.waste) - 1,
                    dest_kind="foundation",
                    dest_index=f_idx,
                    description=f"めくり札の {self.waste[-1].short_name()} を組札へ移動できます",
                )

        for src in range(7):
            col = self.tableau[src]
            first_up = next((i for i, sc in enumerate(col) if sc.face_up), None)
            if first_up is None:
                continue
            head = col[first_up].card
            for dst in range(7):
                if dst == src or not self.can_place_on_tableau(head, dst):
                    continue
                if first_up == 0 and not self.tableau[dst]:
                    continue
                if first_up > 0 or (head.solitaire_rank < 13 and self.tableau[dst]):
                    return MoveHint(
                        source_kind="tableau",
                        source_index=src,
                        card_index=first_up,
                        dest_kind="tableau",
                        dest_index=dst,
                        description=f"{head.short_name()} の列を別の場札へ移動できます",
                    )

        if self.waste:
            card = self.waste[-1]
            for dst in range(7):
                if self.can_place_on_tableau(card, dst):
                    return MoveHint(
                        source_kind="waste",
                        source_index=0,
                        card_index=len(self.waste) - 1,
                        dest_kind="tableau",
                        dest_index=dst,
                        description=f"めくり札の {card.short_name()} を場札へ置けます",
                    )

        if self.stock or self.waste:
            return MoveHint(
                source_kind="stock",
                source_index=0,
                card_index=0,
                dest_kind="stock",
                dest_index=0,
                description="山札をクリックして新しいカードをめくりましょう",
            )

        return None
