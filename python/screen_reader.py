# screen_reader.py
# this file looks at the phone screen and finds the stones
# it also taps on cells. i use adb to control the phone from my mac
# the game has 2 board sizes so call use_board(9) or use_board(11) first

import struct
import subprocess
import time

EMPTY = 0
GREEN = 1        # green joins top and bottom, and moves first
PINK = 2         # pink joins left and right

# the middle of the cell in column c and row r is at
#   x = x0 + dx * c
#   y = y0 + dy * r + dyc * c   (each column to the right is half a hexagon lower)
# i measured these numbers on screenshots (they are for my phone only)
SIZE = 11
x0 = 205
dx = 67
y0 = 515
dy = 77.8
dyc = 39


def use_board(size):
    global SIZE, x0, dx, y0, dy, dyc
    SIZE = size
    if size == 9:
        x0 = 210
        dx = 83
        y0 = 525
        dy = 96.0
        dyc = 48
    else:
        x0 = 205
        dx = 67
        y0 = 515
        dy = 77.8
        dyc = 39


def cell_to_pixel(c, r):
    x = round(x0 + dx * c)
    y = round(y0 + dy * r + dyc * c)
    return x, y


def pixel_to_cell(x, y):
    # same formula but backwards
    c = round((x - x0) / dx)
    r = round((y - y0 - dyc * c) / dy)
    return c, r


class Screenshot:
    # adb exec-out screencap (without -p) gives a small header
    # and then 4 bytes for every pixel (red, green, blue, alpha)
    def __init__(self):
        # adb sometimes gives back nothing or half a picture, so try again a few times
        for attempt in range(5):
            self.data = subprocess.run(["adb", "exec-out", "screencap"], capture_output=True).stdout
            if len(self.data) >= 8:
                self.width, self.height = struct.unpack("<II", self.data[:8])
                if len(self.data) >= self.width * self.height * 4:
                    break
            time.sleep(0.3)
        else:
            raise RuntimeError("adb screencap kept failing")
        self.header = len(self.data) - self.width * self.height * 4

    def colour(self, x, y):
        start = self.header + (y * self.width + x) * 4
        return self.data[start], self.data[start + 1], self.data[start + 2]


def looks_green(colour):
    r, g, b = colour
    return g > 200 and 130 < r < 215 and b < 150


def looks_pink(colour):
    r, g, b = colour
    return r > 190 and g < 120 and 90 < b < 180


def is_board_screen(shot):
    # when the board is on screen this pixel is dark grey (about 37, 37, 37)
    r, g, b = shot.colour(100, 600)
    return 30 <= r <= 45 and 30 <= g <= 45 and 30 <= b <= 45 and abs(r - b) < 4


def read_board(shot):
    # makes a list with SIZE * SIZE numbers, cell number = row * SIZE + column
    board = [EMPTY] * (SIZE * SIZE)
    for r in range(SIZE):
        for c in range(SIZE):
            x, y = cell_to_pixel(c, r)
            colour = shot.colour(x, y)
            if looks_green(colour):
                board[r * SIZE + c] = GREEN
            elif looks_pink(colour):
                board[r * SIZE + c] = PINK
    return board


def my_colour(shot):
    # the small hexagon next to the word You is my colour
    colour = shot.colour(305, 1871)
    if looks_green(colour):
        return GREEN
    if looks_pink(colour):
        return PINK
    return None


def tap_cell(c, r):
    x, y = cell_to_pixel(c, r)
    subprocess.run(["adb", "shell", "input", "tap", str(x), str(y)])
    return x, y


def print_board(board, mark=None):
    symbols = {EMPTY: ".", GREEN: "G", PINK: "P"}
    print("      " + " ".join(str(c % 10) for c in range(SIZE)) + "   <- column")
    for r in range(SIZE):
        line = ""
        for c in range(SIZE):
            if mark == (c, r):
                line += "* "
            else:
                line += symbols[board[r * SIZE + c]] + " "
        print("  " + " " * r + "%-3d" % r + line)
