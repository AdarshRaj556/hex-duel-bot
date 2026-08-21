// hex_engine.cpp
// finds a good move for hex on an 11 x 11 board (or 9 x 9, look at build.sh)
// it uses monte carlo tree search (MCTS) with RAVE and i added 2 more ideas:
//   1. bridge replies in the random games
//   2. a starting score from shortest paths
//
// build:  clang++ -O3 -std=c++17 -pthread hex_engine.cpp -o hex_engine
// run:    ./hex_engine <me> <seconds> <board> [threads] [--no-bridge] [--no-prior]
//           me      1 = green (connects top and bottom, goes first)
//                   2 = pink  (connects left and right)
//           board   one character for each cell: 0 (empty), 1 (green), 2 (pink)
//                   the cell in row r and column c is character number r * SIZE + c
// it prints one line:   MOVE <cell number> <kind> <win chance> <simulations>

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <vector>
using namespace std;

// the board size is set when compiling:  -DBOARD_SIZE=9  (default is 11)
#ifndef BOARD_SIZE
#define BOARD_SIZE 11
#endif
const int SIZE = BOARD_SIZE;
const int CELLS = SIZE * SIZE;
const int EMPTY = 0;
const int GREEN = 1;
const int PINK = 2;

// settings (some can be changed on the command line)
bool useBridge = true;       // idea 1
bool usePrior = true;        // idea 2
int priorVisits = 12;        // how strong the starting score is
double priorSize = 0.10;     // how big the starting bonus is
const double RAVE_K = 400.0; // how long rave is trusted
const double EXPLORE = 0.04; // small bonus for moves that were tried only a few times
const size_t MAX_EDGES = 4000000;   // stop growing the tree after this so it does not use too much memory

// neighbours of every cell
int neighbour[CELLS][6];     // the cells that touch each cell
int neighbourCount[CELLS];   // how many there are (6 inside, fewer at the edge)

// a bridge: if the opponent plays on cell X then "other" is the second
// free cell between the same two stones "a" and "b" 
struct Bridge {
    int other;
    int a;
    int b;
};
Bridge bridges[CELLS][6];
int bridgeCount[CELLS];

void buildTables() {
    int dc[6] = {0, 0, -1, 1, 1, -1};
    int dr[6] = {-1, 1, 0, 0, -1, 1};
    for (int r = 0; r < SIZE; r++) {
        for (int c = 0; c < SIZE; c++) {
            int cell = r * SIZE + c;
            neighbourCount[cell] = 0;
            for (int k = 0; k < 6; k++) {
                int nc = c + dc[k];
                int nr = r + dr[k];
                if (nc >= 0 && nc < SIZE && nr >= 0 && nr < SIZE) {
                    neighbour[cell][neighbourCount[cell]] = nr * SIZE + nc;
                    neighbourCount[cell]++;
                }
            }
        }
    }
    // two cells that touch always share 2 neighbours (inside the board)
    for (int x = 0; x < CELLS; x++) {
        bridgeCount[x] = 0;
        for (int i = 0; i < neighbourCount[x]; i++) {
            int y = neighbour[x][i];
            int shared[6];
            int sharedCount = 0;
            for (int p = 0; p < neighbourCount[x]; p++) {
                for (int q = 0; q < neighbourCount[y]; q++) {
                    if (neighbour[x][p] == neighbour[y][q]) {
                        shared[sharedCount] = neighbour[x][p];
                        sharedCount++;
                    }
                }
            }
            if (sharedCount == 2) {
                Bridge b;
                b.other = y;
                b.a = shared[0];
                b.b = shared[1];
                bridges[x][bridgeCount[x]] = b;
                bridgeCount[x]++;
            }
        }
    }
}

// checks who won. start at one edge and spread over the player's own stones
bool hasWon(const unsigned char* board, int player) {
    bool seen[CELLS];
    int stack[CELLS];
    int top = 0;
    for (int i = 0; i < CELLS; i++) seen[i] = false;
    // put the player's stones on the first edge on the stack
    for (int k = 0; k < SIZE; k++) {
        int cell;
        if (player == GREEN) cell = k;            // top row
        else cell = k * SIZE;                      // left column
        if (board[cell] == player) {
            seen[cell] = true;
            stack[top] = cell;
            top++;
        }
    }
    while (top > 0) {
        top--;
        int cell = stack[top];
        // did it reach the other edge?
        if (player == GREEN && cell / SIZE == SIZE - 1) return true;
        if (player == PINK && cell % SIZE == SIZE - 1) return true;
        for (int i = 0; i < neighbourCount[cell]; i++) {
            int n = neighbour[cell][i];
            if (board[n] == player && !seen[n]) {
                seen[n] = true;
                stack[top] = n;
                top++;
            }
        }
    }
    return false;
}

// my own small random number generator (it is faster than rand())
struct Random {
    unsigned long long state;
    Random(unsigned long long seed) { state = seed * 2654435761ULL + 88172645463325252ULL; }
    unsigned long long next() {
        state ^= state >> 12;
        state ^= state << 25;
        state ^= state >> 27;
        return state * 2685821657736338717ULL;
    }
    // a whole number from 0 to n - 1
    int below(int n) { return (int)((next() >> 32) * (unsigned long long)n >> 32); }
    // a number between 0 and 1
    double fraction() { return (next() >> 11) / 9007199254740992.0; }
};

// idea 2: shortest paths
// how many more stones does a player need to connect their 2 edges?
// own stone costs 0, empty cell costs 1, opponent stone is a wall
const int FAR = 1000;

// distance from one edge (fromStart = true) or the other edge to every cell
void distancesFromEdge(const unsigned char* board, int player, bool fromStart, int* dist) {
    int queue[4096];                 // a queue where i can add at both ends
    int head = 2048;
    int tail = 2048;
    bool done[CELLS];
    int other = GREEN;
    if (player == GREEN) other = PINK;
    for (int i = 0; i < CELLS; i++) {
        dist[i] = FAR;
        done[i] = false;
    }
    for (int k = 0; k < SIZE; k++) {
        int cell;
        if (player == GREEN && fromStart) cell = k;                         // top row
        else if (player == GREEN) cell = (SIZE - 1) * SIZE + k;             // bottom row
        else if (fromStart) cell = k * SIZE;                                // left column
        else cell = k * SIZE + SIZE - 1;                                    // right column
        if (board[cell] == other) continue;
        int cost = 1;
        if (board[cell] == player) cost = 0;
        if (cost < dist[cell]) {
            dist[cell] = cost;
            if (cost == 0) { head--; queue[head] = cell; }
            else { queue[tail] = cell; tail++; }
        }
    }
    while (head < tail) {
        int cell = queue[head];
        head++;
        if (done[cell]) continue;
        done[cell] = true;
        for (int i = 0; i < neighbourCount[cell]; i++) {
            int n = neighbour[cell][i];
            if (board[n] == other) continue;
            int cost = 1;
            if (board[n] == player) cost = 0;
            if (dist[cell] + cost < dist[n]) {
                dist[n] = dist[cell] + cost;
                if (cost == 0) { head--; queue[head] = n; }
                else { queue[tail] = n; tail++; }
            }
        }
    }
}

// for every cell: the fewest new stones needed on a winning line that goes through it
// returns the fewest new stones needed overall
int shortestPathInfo(const unsigned char* board, int player, int* through) {
    int fromStart[CELLS];
    int fromEnd[CELLS];
    distancesFromEdge(board, player, true, fromStart);
    distancesFromEdge(board, player, false, fromEnd);
    int best = FAR;
    for (int k = 0; k < SIZE; k++) {
        int lastCell = k * SIZE + SIZE - 1;                       // right column
        if (player == GREEN) lastCell = (SIZE - 1) * SIZE + k;    // bottom row
        if (fromStart[lastCell] < best) best = fromStart[lastCell];
    }
    for (int cell = 0; cell < CELLS; cell++) {
        if (fromStart[cell] >= FAR || fromEnd[cell] >= FAR) {
            through[cell] = FAR;
        } else {
            int cost = 1;
            if (board[cell] == player) cost = 0;
            through[cell] = fromStart[cell] + fromEnd[cell] - cost;
        }
    }
    return best;
}

// how much bonus a cell gets for being close to a shortest path
double closeness(int extraStones) {
    if (extraStones <= 0) return 1.0;
    if (extraStones == 1) return 0.4;
    return 0.0;
}

// the search tree
// an Edge is one move from one position and it stores the numbers for that move
struct Edge {
    int visits = 0;        // how many times this move was tried here
    float wins = 0;        // how many times the player who made it won
    int raveVisits = 0;    // rave: games where this move was played at any time
    float raveWins = 0;
    int child = -1;        // the position after this move (-1 = not made yet)
    int move = 0;          // the cell
};

struct Node {
    int firstEdge = 0;
    int edgeCount = 0;
    int visits = 0;
    bool expanded = false;
};

struct SearchData {
    vector<Edge> edges;
    vector<Node> nodes;
    long simulations = 0;
    int rootVisits[CELLS];
    double rootWins[CELLS];
};

// makes the list of possible moves for a position
void expandNode(SearchData& data, int nodeIndex, const unsigned char* board, int player) {
    int throughMe[CELLS];
    int throughOpponent[CELLS];
    int bestMe = 0;
    int bestOpponent = 0;
    if (usePrior) {
        bestMe = shortestPathInfo(board, player, throughMe);
        bestOpponent = shortestPathInfo(board, 3 - player, throughOpponent);
    }
    data.nodes[nodeIndex].firstEdge = (int)data.edges.size();
    for (int cell = 0; cell < CELLS; cell++) {
        if (board[cell] != EMPTY) continue;
        Edge e;
        e.move = cell;
        if (usePrior) {
            // cells on my shortest path or the opponent's start a bit higher
            double score = 0.5;
            score += priorSize * closeness(throughMe[cell] - bestMe);
            score += priorSize * closeness(throughOpponent[cell] - bestOpponent);
            e.raveVisits = priorVisits;
            e.raveWins = (float)(priorVisits * score);
        }
        data.edges.push_back(e);
    }
    data.nodes[nodeIndex].edgeCount = (int)data.edges.size() - data.nodes[nodeIndex].firstEdge;
    data.nodes[nodeIndex].expanded = true;
}

// one step on the path from the root down to the new position
struct Step {
    int node;
    int edge;
    int player;
};

// one thread: runs simulations for some seconds
void runSearch(SearchData* dataPtr, const unsigned char* startBoard, int me, double seconds, unsigned long long seed) {
    SearchData& data = *dataPtr;
    Random random(seed);
    data.edges.reserve(1 << 20);
    data.nodes.reserve(1 << 18);
    data.nodes.push_back(Node());
    auto startTime = chrono::steady_clock::now();

    Step path[CELLS + 2];
    unsigned char board[CELLS];
    bool playedBy[3][CELLS];
    int emptyList[CELLS];
    int positionInList[CELLS];

    while (true) {
        // check the clock every 128 simulations
        if (data.simulations % 128 == 0) {
            double elapsed = chrono::duration<double>(chrono::steady_clock::now() - startTime).count();
            if (elapsed >= seconds) break;
        }
        data.simulations++;

        memcpy(board, startBoard, CELLS);
        memset(playedBy, 0, sizeof(playedBy));
        int stones[3] = {0, 0, 0};
        for (int i = 0; i < CELLS; i++) stones[board[i]]++;

        int depth = 0;
        int node = 0;
        int player = me;
        int winner = 0;
        int lastMove = -1;

        // step 1 and 2: go down the tree and add 1 new position
        while (true) {
            if (!data.nodes[node].expanded) {
                if (data.edges.size() > MAX_EDGES) break;
                expandNode(data, node, board, player);
            }
            Node& nd = data.nodes[node];
            if (nd.edgeCount == 0) break;

            double logVisits = log((double)nd.visits + 2.0);
            int bestEdge = -1;
            double bestValue = -1.0;
            for (int k = 0; k < nd.edgeCount; k++) {
                Edge& e = data.edges[nd.firstEdge + k];
                double value;
                if (e.visits == 0) {
                    // never tried so use the rave score and try it soon
                    double rave = 0.5;
                    if (e.raveVisits > 0) rave = e.raveWins / e.raveVisits;
                    value = rave + 0.5 + random.fraction() * 0.01;
                } else {
                    double beta = sqrt(RAVE_K / (3.0 * e.visits + RAVE_K));
                    double rave = 0.5;
                    if (e.raveVisits > 0) rave = e.raveWins / e.raveVisits;
                    double own = e.wins / e.visits;
                    value = (1 - beta) * own + beta * rave + EXPLORE * sqrt(logVisits / e.visits);
                }
                if (value > bestValue) {
                    bestValue = value;
                    bestEdge = nd.firstEdge + k;
                }
            }
            Edge& chosen = data.edges[bestEdge];
            path[depth].node = node;
            path[depth].edge = bestEdge;
            path[depth].player = player;
            depth++;

            board[chosen.move] = player;
            stones[player]++;
            playedBy[player][chosen.move] = true;
            lastMove = chosen.move;
            bool firstTime = (chosen.visits == 0);

            // a player needs at least SIZE stones to win so only check after that
            if (stones[player] >= SIZE && hasWon(board, player)) {
                winner = player;
                break;
            }
            player = 3 - player;
            if (firstTime) break;
            if (chosen.child < 0) {
                chosen.child = (int)data.nodes.size();
                data.nodes.push_back(Node());
            }
            node = chosen.child;
        }

        // step 3: finish the game with random moves
        if (winner == 0) {
            int count = 0;
            for (int i = 0; i < CELLS; i++) {
                if (board[i] == EMPTY) {
                    emptyList[count] = i;
                    positionInList[i] = count;
                    count++;
                }
            }
            while (count > 0) {
                int cell = -1;
                // idea 1: if the last move went into my bridge then take the other cell
                if (useBridge && lastMove >= 0) {
                    for (int k = 0; k < bridgeCount[lastMove]; k++) {
                        Bridge& b = bridges[lastMove][k];
                        if (board[b.other] == EMPTY && board[b.a] == player && board[b.b] == player) {
                            cell = b.other;
                            break;
                        }
                    }
                }
                if (cell < 0) cell = emptyList[random.below(count)];
                // remove the cell from the list of empty cells
                int index = positionInList[cell];
                count--;
                int lastInList = emptyList[count];
                emptyList[index] = lastInList;
                positionInList[lastInList] = index;

                board[cell] = player;
                playedBy[player][cell] = true;
                lastMove = cell;
                player = 3 - player;
            }
            // hex has no draws so if green did not win then pink did
            if (hasWon(board, GREEN)) winner = GREEN;
            else winner = PINK;
        }

        // step 4: go back up and update the numbers
        for (int d = 0; d < depth; d++) {
            Node& nd = data.nodes[path[d].node];
            nd.visits++;
            Edge& chosen = data.edges[path[d].edge];
            chosen.visits++;
            bool playerWon = (winner == path[d].player);
            if (playerWon) chosen.wins += 1;
            // rave: every move this player made later in the game also gets a point
            for (int k = 0; k < nd.edgeCount; k++) {
                Edge& e = data.edges[nd.firstEdge + k];
                if (playedBy[path[d].player][e.move]) {
                    e.raveVisits++;
                    if (playerWon) e.raveWins += 1;
                }
            }
        }
    }

    // save the numbers of the first level for the final decision
    for (int i = 0; i < CELLS; i++) {
        data.rootVisits[i] = 0;
        data.rootWins[i] = 0;
    }
    Node& root = data.nodes[0];
    for (int k = 0; k < root.edgeCount; k++) {
        Edge& e = data.edges[root.firstEdge + k];
        data.rootVisits[e.move] = e.visits;
        data.rootWins[e.move] = e.wins;
    }
}

// quick check: win now or stop the opponent from winning now
int findForcedMove(unsigned char* board, int me) {
    int opponent = 3 - me;
    for (int cell = 0; cell < CELLS; cell++) {
        if (board[cell] != EMPTY) continue;
        board[cell] = me;
        bool win = hasWon(board, me);
        board[cell] = EMPTY;
        if (win) return cell;
    }
    for (int cell = 0; cell < CELLS; cell++) {
        if (board[cell] != EMPTY) continue;
        board[cell] = opponent;
        bool win = hasWon(board, opponent);
        board[cell] = EMPTY;
        if (win) return cell;
    }
    return -1;
}

int main(int argc, char** argv) {
    buildTables();

    // "--test <board>" only says who is connected (i use it to check my code)
    if (argc >= 3 && string(argv[1]) == "--test") {
        unsigned char board[CELLS];
        if (strlen(argv[2]) != CELLS) { printf("bad board\n"); return 1; }
        for (int i = 0; i < CELLS; i++) board[i] = argv[2][i] - '0';
        if (hasWon(board, GREEN)) printf("G\n");
        else if (hasWon(board, PINK)) printf("P\n");
        else printf("-\n");
        return 0;
    }
    if (argc < 4) {
        printf("usage: %s <me 1|2> <seconds> <board 121 chars> [threads] [--no-bridge] [--no-prior]\n", argv[0]);
        return 1;
    }
    int me = atoi(argv[1]);
    double seconds = atof(argv[2]);
    if (strlen(argv[3]) != CELLS || (me != 1 && me != 2)) { printf("bad arguments\n"); return 1; }
    unsigned char board[CELLS];
    for (int i = 0; i < CELLS; i++) board[i] = argv[3][i] - '0';

    int threads = (int)thread::hardware_concurrency() - 1;
    if (threads < 1) threads = 1;
    for (int i = 4; i < argc; i++) {
        string a = argv[i];
        if (a == "--no-bridge") useBridge = false;
        else if (a == "--no-prior") usePrior = false;
        else threads = atoi(argv[i]);
    }

    // first move: take the centre
    int stones = 0;
    for (int i = 0; i < CELLS; i++) if (board[i] != EMPTY) stones++;
    int centre = (SIZE / 2) * SIZE + SIZE / 2;
    if (stones == 0 || (stones == 1 && board[centre] == EMPTY)) {
        printf("MOVE %d opening 0.5 0\n", centre);
        return 0;
    }
    int forced = findForcedMove(board, me);
    if (forced >= 0) {
        printf("MOVE %d forced 1.0 0\n", forced);
        return 0;
    }

    // run the search on several threads, each thread has its own tree
    vector<SearchData> results(threads);
    vector<thread> workers;
    unsigned long long seed = chrono::steady_clock::now().time_since_epoch().count();
    for (int t = 0; t < threads; t++) {
        workers.push_back(thread(runSearch, &results[t], board, me, seconds, seed + 7919ULL * (t + 1)));
    }
    for (int t = 0; t < threads; t++) workers[t].join();

    // add up the first-level numbers from all threads
    long totalSimulations = 0;
    long visits[CELLS];
    double wins[CELLS];
    for (int i = 0; i < CELLS; i++) { visits[i] = 0; wins[i] = 0; }
    for (int t = 0; t < threads; t++) {
        totalSimulations += results[t].simulations;
        for (int i = 0; i < CELLS; i++) {
            visits[i] += results[t].rootVisits[i];
            wins[i] += results[t].rootWins[i];
        }
    }
    // play the move that was tried the most
    int best = -1;
    for (int i = 0; i < CELLS; i++) {
        if (visits[i] > 0 && (best < 0 || visits[i] > visits[best])) best = i;
    }
    if (best < 0) {
        for (int i = 0; i < CELLS; i++) if (board[i] == EMPTY) { best = i; break; }
        printf("MOVE %d search 0.5 0\n", best);
        return 0;
    }
    printf("MOVE %d search %.4f %ld\n", best, wins[best] / visits[best], totalSimulations);
    return 0;
}
