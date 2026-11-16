"""Command-line interface for the Sokoban solvers."""

import argparse
from contextlib import nullcontext, redirect_stdout
from pathlib import Path

from BreadthFirstSearch import BreadthFirstSearch
from IDAStar import IDAStar
from Puzzle import Puzzle
from State import State


SOLVERS = {
    "bfs": BreadthFirstSearch,
    "idastar": IDAStar,
}


def main():
    parser = argparse.ArgumentParser(description="Solve Sokoban puzzles")
    parser.add_argument(
        "path",
        nargs="?",
        type=Path,
        default=Path(__file__).resolve().parent / "tests" / "test_puzzles" / "medium.txt",
        help="map file or folder containing .txt maps",
    )
    parser.add_argument(
        "--algorithm",
        choices=sorted(SOLVERS),
        default="idastar",
        help="search algorithm to use (default: idastar)",
    )
    parser.add_argument("--time-limit", type=float, default=None, metavar="SECONDS",
                        help="time limit for each map")
    parser.add_argument("--output", type=Path, default=None, metavar="FILE",
                        help="also write everything printed to this file")
    parser.add_argument("--no-deadlocks", action="store_true",
                        help="turn off static deadlock pruning")
    parser.add_argument("--no-sorting", action="store_true",
                        help="turn off move ordering")
    parser.add_argument("--no-frozen-check", action="store_true",
                        help="turn off frozen box pruning")
    parser.add_argument("--quiet-on", action="store_true",
                        help="do not print every state in a completed path")
    args = parser.parse_args()

    if args.time_limit is not None and args.time_limit <= 0:
        parser.error("--time-limit must be positive")

    target = args.path.expanduser()
    if target.is_file():
        files = [target]
    elif target.is_dir():
        files = sorted(
            file for file in target.iterdir()
            if file.is_file() and file.suffix.lower() == ".txt"
        )
        if not files:
            parser.error(f"No .txt map files found in: {target}")
    else:
        parser.error(f"File or folder does not exist: {target}")

    output_file = None
    if args.output is not None:
        output_file = open(args.output.expanduser(), "w", encoding="utf-8", buffering=1)

    try:
        with redirect_stdout(output_file) if output_file else nullcontext():
            solved_files = []
            for puzzle_file in files:
                print(f"\n=== {puzzle_file} ===", flush=True)
                try:
                    solved = solve_file(
                        puzzle_file,
                        time_limit=args.time_limit,
                        useDeadlocks=not args.no_deadlocks,
                        sortStates=not args.no_sorting,
                        checkFrozenBox=not args.no_frozen_check,
                        quiet=args.quiet_on,
                        algorithm=args.algorithm,
                    )
                    if solved:
                        solved_files.append(puzzle_file.name)
                except (OSError, UnicodeError, ValueError) as error:
                    print(f"Could not solve {puzzle_file.name}: {error}")
                    if len(files) == 1:
                        raise SystemExit(1)

            print()
            print(f"Solved {len(solved_files)} out of {len(files)} puzzles:")
            for name in solved_files:
                print(f"  {name}")
    finally:
        if output_file is not None:
            output_file.close()


def solve_file(
    puzzle_file,
    time_limit=None,
    useDeadlocks=True,
    sortStates=True,
    checkFrozenBox=True,
    quiet=False,
    algorithm="idastar",
):
    """Print the initial board and solve one puzzle with the selected search."""
    board_text = puzzle_file.read_text()
    puzzle = Puzzle()
    puzzle.parsePuzzleFile(puzzle_file)
    puzzle.useDeadlocks = useDeadlocks
    puzzle.sortStates = sortStates
    puzzle.checkFrozenBox = checkFrozenBox

    print(f"Algorithm: {algorithm}")
    print("Initial board:")
    print(board_text.rstrip("\n"))
    print(flush=True)

    if algorithm == "bfs":
        # BFS defaults to the bare baseline: no deadlock pruning or goal ordering.
        solver = BreadthFirstSearch(puzzle, time_limit=time_limit)
    else:
        solver = IDAStar(puzzle, time_limit=time_limit)

    solved = False
    try:
        solution = solver.solve()
    except TimeoutError:
        print("Time limit reached; no solution found within the limit.")
    else:
        if solution is None:
            print("No solution exists.")
        else:
            solved = True
            state = puzzle.startState
            for step, (box, direction) in enumerate(solution, 1):
                next_state = puzzle.applySinglePush(state, box, direction)
                state = State(next_state.boxes, box)
                if not quiet:
                    print(f"Step {step}:")
                    puzzle.printCurrentPuzzle(state)
            print(f"Solved: {len(solution)} pushes")

    print(f"Expanded states: {solver.nodes_expanded}")
    print(f"Running time: {solver.elapsed_seconds:.6f} seconds")
    return solved


if __name__ == "__main__":
    main()
