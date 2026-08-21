#!/bin/bash
# builds the engine for both board sizes
cd "$(dirname "$0")"
clang++ -O3 -std=c++17 -pthread hex_engine.cpp -o hex_engine              # 11 x 11
clang++ -O3 -std=c++17 -pthread -DBOARD_SIZE=9 hex_engine.cpp -o hex_engine_9   # 9 x 9
echo "built hex_engine (11x11) and hex_engine_9 (9x9)"
