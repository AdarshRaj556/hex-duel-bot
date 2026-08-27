# Hex Duels Bot

This is a bot that plays the mobile game Hex Duels on my android phone.
It looks at the screen, picks a move with Monte Carlo Tree Search and taps it.

In Hex, green has to connect top and bottom and pink has to connect left and right.
Nobody can draw, one player always wins.

## How it works

1. take a screenshot with adb and read the colour in the middle of each cell
2. the C++ engine plays a lot of random games from the current board and counts which first move wins the most (MCTS with UCT and RAVE)
3. play the move that was tried the most
4. tap it with `adb shell input tap x y`

## Files

```
cpp/       hex_engine.cpp, build.sh
python/    screen_reader.py, play_on_phone.py, python_engine.py,
           compare_engines.py, hex_helper.py, tap_button.py
```

## How to run

You need a mac with adb, clang++, python 3 and a phone with usb debugging on.

```bash
cd cpp
./build.sh        # makes hex_engine (11x11) and hex_engine_9 (9x9)
adb devices       # check that the phone shows up
cd ../python
python3 play_on_phone.py --time 4        # use --size 9 for the 9x9 board
```

Run the script first and then start a game on the phone.

To test the engine without the phone:

```bash
cd python
python3 compare_engines.py "../cpp/hex_engine" "../cpp/hex_engine --no-bridge --no-prior" 6 0.4
```

## Options

- `--time` (play_on_phone.py): max seconds to think for one move
- `--clock` (play_on_phone.py): my whole game clock, default is 115 of the 120 seconds
- `--no-bridge` and `--no-prior` (hex_engine): turn off one of my 2 ideas so i can test it
- `x0, dx, y0, dy, dyc` (screen_reader.py): where the cells are on the screen, need to be changed for another phone

## Problems

- the screen positions only work for my phone (1080 x 2340) and the 2 board sizes (9x9 and 11x11)
- the bot cannot read the game clock, it only guesses
- i only tested with a few games (6 to 12 per test), so the results are not proof
