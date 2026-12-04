# play_on_phone.py
# plays one game of Hex Duels on the phone
#
#   python3 play_on_phone.py                  11 x 11 board, C++ engine, 4 seconds max per move
#   python3 play_on_phone.py --size 9         the old 9 x 9 board
#   python3 play_on_phone.py --time 3         3 seconds max per move
#   python3 play_on_phone.py --engine python  use the slow python engine
#
# run this first and then start a game on the phone
# what the loop does: look at the screen, if it is my turn ask the engine, tap the move

import argparse
import os
import subprocess
import time

import python_engine
import screen_reader as screen

folder = os.path.dirname(os.path.abspath(__file__))
cpp_program = ""


def ask_cpp_engine(board, me, seconds):
    text = "".join(str(v) for v in board)
    answer = subprocess.run([cpp_program, str(me), str(seconds), text], capture_output=True, text=True).stdout.split()
    # the c++ program prints:  MOVE <cell> <opening|forced|search> <win chance> <simulations>
    cell = int(answer[1])
    chance = float(answer[3])
    simulations = int(answer[4])
    return cell, chance, simulations


def ask_python_engine(board, me, seconds):
    return python_engine.choose_move(board, me, seconds)


def is_my_turn(board, me):
    # green goes first so it is green's turn when both have the same number of stones
    green = board.count(screen.GREEN)
    pink = board.count(screen.PINK)
    if me == screen.GREEN:
        return green == pink
    return green == pink + 1


def how_long_to_think(stones, seconds_used, clock, max_time):
    # guess how many moves i still have to make and split the time between them
    empty = screen.SIZE * screen.SIZE - stones
    moves_left = empty * 0.2 + 3
    seconds = (clock - seconds_used) / moves_left
    if seconds > max_time:
        seconds = max_time
    if seconds < 0.3:
        seconds = 0.3
    return seconds


parser = argparse.ArgumentParser()
parser.add_argument("--time", type=float, default=4.0, help="most seconds to think per move")
parser.add_argument("--clock", type=float, default=115.0, help="my game clock in seconds (the game gives 120)")
parser.add_argument("--wait", type=float, default=90, help="seconds to wait for a game to start")
parser.add_argument("--engine", default="cpp", help="cpp or python")
parser.add_argument("--debug", action="store_true", help="print why the loop is waiting")
parser.add_argument("--size", type=int, default=11, help="board size, 9 or 11")
args = parser.parse_args()

screen.use_board(args.size)
python_engine.set_board_size(args.size)
if args.size == 11:
    cpp_program = os.path.join(folder, "..", "cpp", "hex_engine")
else:
    cpp_program = os.path.join(folder, "..", "cpp", "hex_engine_9")
if args.engine == "cpp" and not os.path.exists(cpp_program):
    print("Build the C++ engines first:  cd ../cpp && ./build.sh")
    raise SystemExit

start_of_program = time.time()
last_seen_board_screen = time.time()
game_started = False
told_colour = False
previous_board = None
known_board = [screen.EMPTY] * (screen.SIZE * screen.SIZE)
last_stone_count = -1
last_tap_time = 0.0       # when i last tapped a move
errors_in_a_row = 0
seconds_used = 0.0

while True:
    try:
        shot = screen.Screenshot()
        errors_in_a_row = 0

        # check if the game screen is open
        if not screen.is_board_screen(shot):
            if game_started and time.time() - last_seen_board_screen > 8:
                print("The game screen is gone, so the game is over.")
                break
            if not game_started and time.time() - start_of_program > args.wait:
                print("No game started, stopping.")
                break
            time.sleep(0.3)
            continue

        game_started = True
        last_seen_board_screen = time.time()
        me = screen.my_colour(shot)
        board = screen.read_board(shot)
        if me is None:
            time.sleep(0.2)
            continue

        # only continue if 2 screenshots in a row show the same board
        # because a stone that is still sliding in can be read wrong
        if board != previous_board:
            if previous_board is not None and args.debug:
                diff = [i for i in range(len(board)) if board[i] != previous_board[i]]
                print("[%.1f] board changed at cells %s" % (time.time() - start_of_program, diff))
            previous_board = board
            continue

        if python_engine.has_won(board, screen.GREEN) or python_engine.has_won(board, screen.PINK):
            time.sleep(0.3)
            continue

        if not told_colour:
            if me == screen.GREEN:
                print("Game found. I am green (top to bottom).")
            else:
                print("Game found. I am pink (left to right).")
            told_colour = True

        # print what the opponent played
        for cell in range(screen.SIZE * screen.SIZE):
            if board[cell] != screen.EMPTY and board[cell] != me and known_board[cell] == screen.EMPTY:
                print("opponent played: column %d, row %d" % (cell % screen.SIZE, cell // screen.SIZE))
        known_board = board[:]

        stone_count = board.count(screen.GREEN) + board.count(screen.PINK)
        if not is_my_turn(board, me) or (stone_count == last_stone_count and time.time() - last_tap_time < 1.5):
            if args.debug:
                print("[%.1f] waiting: stones=%d green=%d pink=%d last=%d" % (time.time() - start_of_program, stone_count, board.count(1), board.count(2), last_stone_count))
            continue

        # my turn
        turn_start = time.time()
        think_time = how_long_to_think(stone_count, seconds_used, args.clock, args.time)
        print("my turn (%d stones on the board), thinking %.1f s" % (stone_count, think_time))

        if args.engine == "cpp":
            cell, chance, simulations = ask_cpp_engine(board, me, think_time)
        else:
            cell, chance, simulations = ask_python_engine(board, me, think_time)
        column = cell % screen.SIZE
        row = cell // screen.SIZE
        x, y = screen.tap_cell(column, row)

        seconds_used += time.time() - turn_start
        last_stone_count = stone_count
        last_tap_time = time.time()
        known_board[cell] = me
        if simulations > 0:
            print("I play: column %d, row %d  (tap x=%d y=%d)  win chance about %.0f%% after %d games" % (column, row, x, y, chance * 100, simulations))
        else:
            print("I play: column %d, row %d  (tap x=%d y=%d)  a quick move, no search needed" % (column, row, x, y))
        board_after = board[:]
        board_after[cell] = me
        screen.print_board(board_after, (column, row))
        previous_board = None
    except Exception as problem:
        # adb can fail for a moment, the engine can fail, etc. never stop because of that
        errors_in_a_row += 1
        print("problem (%s), trying again" % problem)
        if errors_in_a_row > 30:
            print("too many problems in a row, stopping")
            break
        time.sleep(0.5)
    else:
        errors_in_a_row = 0
