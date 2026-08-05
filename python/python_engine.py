# python_engine.py
# a hex move finder in plain python. it uses MCTS (monte carlo tree search) with or without RAVE
# it is a lot slower than the c++ engine but it is short and easy to read
# it works for any board size (i used 9 and 11). call set_board_size(9) to change it
#
# the cells are numbered 0 to SIZE*SIZE-1, cell = row * SIZE + column
# green connects top and bottom and goes first
# pink connects left and right

import math
import random
import time

EMPTY = 0
GREEN = 1
PINK = 2

SIZE = 11
CELLS = 121
neighbours = []          # neighbours[cell] = the cells that touch it

RAVE_K = 400.0           # how long rave is trusted (bigger = longer)
EXPLORE_RAVE = 0.04      # small bonus for moves that were tried only a few times (rave version)
EXPLORE_PLAIN = 0.6      # bigger bonus for the plain version

# the 6 neighbours of a hexagon as (column change, row change)
DIRECTIONS = [(0, -1), (0, 1), (-1, 0), (1, 0), (1, -1), (-1, 1)]


def set_board_size(n):
    # sets the board size and makes the neighbours table
    global SIZE, CELLS, neighbours
    SIZE = n
    CELLS = n * n
    neighbours = []
    for r in range(SIZE):
        for c in range(SIZE):
            touching = []
            for dc, dr in DIRECTIONS:
                nc = c + dc
                nr = r + dr
                if 0 <= nc < SIZE and 0 <= nr < SIZE:
                    touching.append(nr * SIZE + nc)
            neighbours.append(touching)


set_board_size(11)


def other(player):
    if player == GREEN:
        return PINK
    return GREEN


def has_won(board, player):
    # start at the first edge and spread over the player's own stones (like paint)
    # if it reaches the other edge then the player won
    if player == GREEN:
        first_edge = list(range(SIZE))                     # top row
    else:
        first_edge = [r * SIZE for r in range(SIZE)]       # left column
    stack = [cell for cell in first_edge if board[cell] == player]
    seen = set(stack)
    while len(stack) > 0:
        cell = stack.pop()
        if player == GREEN and cell // SIZE == SIZE - 1:   # bottom row reached
            return True
        if player == PINK and cell % SIZE == SIZE - 1:     # right column reached
            return True
        for n in neighbours[cell]:
            if board[n] == player and n not in seen:
                seen.add(n)
                stack.append(n)
    return False


def forced_move(board, me):
    # finds a move that wins right now or a move that stops the opponent from winning
    empties = [i for i in range(CELLS) if board[i] == EMPTY]
    for cell in empties:
        board[cell] = me
        win = has_won(board, me)
        board[cell] = EMPTY
        if win:
            return cell
    opponent = other(me)
    for cell in empties:
        board[cell] = opponent
        win = has_won(board, opponent)
        board[cell] = EMPTY
        if win:
            return cell
    return None


class Node:
    # one position in the tree
    def __init__(self, move, mover):
        self.move = move          # the move that led to this position
        self.mover = mover        # who made that move
        self.children = {}        # move -> Node
        self.wins = 0.0           # wins for the player who made the move
        self.visits = 0
        self.rave_wins = 0.0      # rave: games where this move was played at any time
        self.rave_visits = 0
        self.expanded = False


def pick_child(node, use_rave):
    # picks which move to follow next (step 1 of mcts)
    log_visits = math.log(node.visits + 2)
    best_child = None
    best_value = -1.0
    for child in node.children.values():
        if child.rave_visits > 0:
            rave = child.rave_wins / child.rave_visits
        else:
            rave = 0.5
        if child.visits == 0:
            # never tried so try it soon
            if use_rave:
                value = rave + 0.5 + random.random() * 0.01
            else:
                value = 1000 + random.random()
        elif use_rave:
            beta = math.sqrt(RAVE_K / (3 * child.visits + RAVE_K))
            own = child.wins / child.visits
            value = (1 - beta) * own + beta * rave + EXPLORE_RAVE * math.sqrt(log_visits / child.visits)
        else:
            own = child.wins / child.visits
            value = own + EXPLORE_PLAIN * math.sqrt(log_visits / child.visits)
        if value > best_value:
            best_value = value
            best_child = child
    return best_child


def choose_move(board, me, seconds, use_rave=True):
    # gives back (cell, win chance, number of simulations)
    centre = (SIZE // 2) * SIZE + SIZE // 2
    stones = sum(1 for v in board if v != EMPTY)
    if stones == 0 or (stones == 1 and board[centre] == EMPTY):
        return centre, 0.5, 0
    forced = forced_move(board[:], me)
    if forced is not None:
        return forced, 1.0, 0

    root = Node(None, other(me))
    end_time = time.time() + seconds
    simulations = 0
    while time.time() < end_time:
        simulations += 1
        b = board[:]
        node = root
        player = me
        path = []                              # list of (node, player who moves there)
        played = {GREEN: set(), PINK: set()}   # moves each player made in this game

        # step 1 and 2: go down the tree and add 1 new position
        while True:
            if not node.expanded:
                for cell in range(CELLS):
                    if b[cell] == EMPTY:
                        node.children[cell] = Node(cell, player)
                node.expanded = True
            if len(node.children) == 0:
                break
            path.append((node, player))
            node = pick_child(node, use_rave)
            b[node.move] = player
            played[player].add(node.move)
            first_time = (node.visits == 0)
            player = other(player)
            if first_time:
                path.append((node, player))
                break

        # step 3: finish the game with random moves
        rest = [i for i in range(CELLS) if b[i] == EMPTY]
        random.shuffle(rest)
        p = player
        for cell in rest:
            b[cell] = p
            played[p].add(cell)
            p = other(p)
        # hex has no draws so if green did not win then pink did
        if has_won(b, GREEN):
            winner = GREEN
        else:
            winner = PINK

        # step 4: go back up and update the numbers
        for node, to_move in path:
            node.visits += 1
            if node.mover == winner:
                node.wins += 1
            for move, child in node.children.items():
                if move in played[to_move]:
                    child.rave_visits += 1
                    if winner == to_move:
                        child.rave_wins += 1

    # play the move that was tried the most
    best = None
    for child in root.children.values():
        if best is None or child.visits > best.visits:
            best = child
    return best.move, best.wins / max(1, best.visits), simulations
