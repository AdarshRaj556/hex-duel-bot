# hex_helper.py
# the first tool i made. you type the opponent's move and it suggests a move
# it does not read the screen
#
#   python3 hex_helper.py --me green --size 9        i am green on a 9 x 9 board (i go first)
#   python3 hex_helper.py --me pink --size 11 --tap  i am pink on 11 x 11, and it taps my move on the phone
#
# commands:
#   o C R    opponent played at column C, row R (then it suggests my move)
#   m C R    i played at column C, row R myself
#   go       suggest a move for the board right now
#   undo     take back the last move
#   show     print the board
#   q        quit

import argparse

import python_engine as engine
import screen_reader as screen

parser = argparse.ArgumentParser()
parser.add_argument("--me", default="green", help="green or pink")
parser.add_argument("--size", type=int, default=9, help="board size, 9 or 11")
parser.add_argument("--time", type=float, default=1.5, help="seconds to think")
parser.add_argument("--tap", action="store_true", help="tap the suggested move on the phone")
args = parser.parse_args()

engine.set_board_size(args.size)
screen.use_board(args.size)
if args.me == "green":
    me = engine.GREEN
else:
    me = engine.PINK
opponent = engine.other(me)
board = [engine.EMPTY] * engine.CELLS
history = []            # all moves so far as (cell, player)


def player_to_move():
    # green goes first so green plays when the number of moves is even
    if len(history) % 2 == 0:
        return engine.GREEN
    return engine.PINK


def place(column, row, player):
    if column < 0 or column >= engine.SIZE or row < 0 or row >= engine.SIZE:
        print("that cell is outside the board")
        return False
    cell = row * engine.SIZE + column
    if board[cell] != engine.EMPTY:
        print("that cell is already taken")
        return False
    board[cell] = player
    history.append((cell, player))
    return True


def suggest():
    if engine.has_won(board, engine.GREEN) or engine.has_won(board, engine.PINK):
        print("the game is over")
        return
    if player_to_move() != me:
        print("it is not my turn")
        return
    cell, chance, simulations = engine.choose_move(board, me, args.time)
    column = cell % engine.SIZE
    row = cell // engine.SIZE
    print("play column %d, row %d   (win chance about %.0f%%, %d simulated games)" % (column, row, chance * 100, simulations))
    if args.tap:
        screen.tap_cell(column, row)
    place(column, row, me)


print("I am %s on a %d x %d board." % (args.me, args.size, args.size))
if me == engine.GREEN:
    print("I move first:")
    suggest()

while True:
    words = input("> ").strip().split()
    if len(words) == 0:
        continue
    command = words[0]
    if command == "q":
        break
    elif command == "show":
        screen.print_board(board)
    elif command == "go":
        suggest()
    elif command == "undo":
        if len(history) > 0:
            cell, player = history.pop()
            board[cell] = engine.EMPTY
            print("took back the last move")
    elif (command == "o" or command == "m") and len(words) == 3:
        column = int(words[1])
        row = int(words[2])
        if command == "o":
            player = opponent
        else:
            player = me
        if place(column, row, player):
            if engine.has_won(board, player):
                print("that move wins the game")
            elif command == "o":
                suggest()
    else:
        print("commands: o C R | m C R | go | undo | show | q")
