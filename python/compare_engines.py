# compare_engines.py
# makes two engines play against each other (no phone needed) to see which one is stronger
#
#   python3 compare_engines.py "../cpp/hex_engine" "../cpp/hex_engine --no-bridge --no-prior" 12 0.4
#   python3 compare_engines.py "../cpp/hex_engine --no-bridge" "../cpp/hex_engine --no-bridge --no-prior" 12 0.4
#
# the first engine is the one i am testing, the second one is the one to beat
# arguments: engine A, engine B, number of games, seconds per move, board size (optional, default 11)
# the colours switch every game because green goes first and that is an advantage

import subprocess
import sys

import python_engine as hex_rules


def ask(engine_command, board, player, seconds):
    parts = engine_command.split()
    text = "".join(str(v) for v in board)
    # parts[0] is the program, extra words like --no-bridge go after the board
    command = [parts[0], str(player), str(seconds), text] + parts[1:]
    output = subprocess.run(command, capture_output=True, text=True).stdout.split()
    return int(output[1])


def play_one_game(engine_a, engine_b, a_is_green, seconds):
    board = [0] * hex_rules.CELLS
    player = hex_rules.GREEN
    while True:
        a_to_move = (player == hex_rules.GREEN) == a_is_green
        if a_to_move:
            engine = engine_a
        else:
            engine = engine_b
        cell = ask(engine, board, player, seconds)
        board[cell] = player
        if hex_rules.has_won(board, player):
            return a_to_move            # True if engine A just won
        player = hex_rules.other(player)


def main():
    engine_a = sys.argv[1]
    engine_b = sys.argv[2]
    games = int(sys.argv[3])
    seconds = float(sys.argv[4])
    if len(sys.argv) > 5:
        hex_rules.set_board_size(int(sys.argv[5]))
    a_wins = 0
    for g in range(games):
        a_is_green = (g % 2 == 0)
        a_won = play_one_game(engine_a, engine_b, a_is_green, seconds)
        if a_won:
            a_wins += 1
            print("game %d: engine A won" % (g + 1), flush=True)
        else:
            print("game %d: engine A lost" % (g + 1), flush=True)
    print("RESULT: engine A won %d of %d games" % (a_wins, games), flush=True)


if __name__ == "__main__":
    main()
