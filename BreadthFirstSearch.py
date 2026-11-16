"""Push-based breadth-first search for Sokoban puzzles."""

from collections import deque
from math import inf
from time import perf_counter


class BreadthFirstSearch:
    """Find a minimum-push solution using an unweighted FIFO search.

    The solver uses the same result and metric interface as ``IDAStar``:
    ``solve()`` returns push actions, ``nodes_expanded`` counts expanded
    states, and ``elapsed_seconds`` measures the search. Deadlock and move
    ordering options are read from the supplied Puzzle when available.
    """

    def __init__(self, puzzle, time_limit=None):
        self.puzzle = puzzle
        self.time_limit = time_limit
        self.nodes_expanded = 0
        self.thresholds = []
        self.elapsed_seconds = 0.0
        self.deadline = inf

    def solve(self):
        """Return push actions, ``[]`` if solved, or ``None`` if unsolvable."""
        if self.time_limit is not None and self.time_limit <= 0:
            raise ValueError("time_limit must be positive")

        started = perf_counter()
        self.nodes_expanded = 0
        self.thresholds = []
        self.deadline = (
            started + self.time_limit if self.time_limit is not None else inf
        )

        try:
            # Current main computes static dead squares while parsing. The
            # earlier acao Puzzle API does not, so initialize them there.
            if not hasattr(self.puzzle, "useDeadlocks"):
                self.puzzle.findDeadlocks()

            start_state = self.puzzle.startState
            if self._is_deadlocked(start_state):
                return None

            frontier = deque([start_state])
            parents = {start_state: None}

            while frontier:
                self._check_time()
                state = frontier.popleft()
                if self.puzzle.hasReachedGoal(state):
                    return self._reconstruct_path(state, parents)

                self.nodes_expanded += 1
                pushable = self.puzzle.allPushes(state)
                for box, direction in self._ordered_pushes(state, pushable):
                    next_state = self.puzzle.applySinglePush(state, box, direction)
                    if next_state in parents:
                        continue
                    moved_box = (box[0] + direction[0], box[1] + direction[1])
                    if self._is_deadlocked(next_state, moved_box):
                        continue

                    parents[next_state] = (state, (box, direction))
                    frontier.append(next_state)

            return None
        finally:
            self.elapsed_seconds = perf_counter() - started

    def check_time(self):
        if perf_counter() >= self.deadline:
            raise TimeoutError("BFS time limit exceeded")

    # Retain the private spelling used by the earlier IDAStar implementation.
    _check_time = check_time

    def _is_deadlocked(self, state, moved_box=None):
        """Apply the Puzzle API's configured deadlock checks."""
        checker = getattr(self.puzzle, "isDeadlocked", None)
        if checker is not None:
            # Compatibility with acao's Puzzle API, which combines static and
            # explicit 2x2 checks in one method.
            return checker(state)

        if (getattr(self.puzzle, "useDeadlocks", True)
                and state.boxes & self.puzzle.deadlocks):
            return True

        if (moved_box is not None
                and getattr(self.puzzle, "checkFrozenBox", False)
                and self.puzzle.isFrozenDeadlock(state, moved_box)):
            return True
        return False

    def _ordered_pushes(self, state, pushable):
        """Match IDAStar's ordering policy when Puzzle exposes that option."""
        moves = [
            (box, direction)
            for box in sorted(pushable)
            for direction in sorted(pushable[box])
        ]
        if (not getattr(self.puzzle, "sortStates", False)
                or not hasattr(self.puzzle, "canGoStraightIntoGoal")):
            return moves

        straight = [
            move for move in moves
            if self.puzzle.canGoStraightIntoGoal(state, move[0], move[1])
        ]
        straight_set = set(straight)
        return straight + [move for move in moves if move not in straight_set]

    @staticmethod
    def _reconstruct_path(state, parents):
        path = []
        while parents[state] is not None:
            parent, action = parents[state]
            path.append(action)
            state = parent
        path.reverse()
        return path
