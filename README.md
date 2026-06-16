# ⚡ NEON SNAKE: CYBER ARCADE ⚡

A high-performance, polished, retro-cyberpunk themed Snake game built in Python using **Tkinter** and standard libraries.

---

## 🎮 Game Features
1. **Three Game Modes**:
   - **Classic Mode**: Standard gameplay. Crashing into the outer walls is lethal.
   - **Portal Mode**: Screen borders wrap around. Going off-screen spawns the snake on the opposite side.
   - **Obstacles Mode**: Wall barriers spawn in the arena as your score and level increase.
2. **Dynamic Power-ups**:
   - 🍎 **Apple (Red)**: Regular food (+1 score, grows tail).
   - ⭐ **Golden Star (Yellow)**: Rare speed bonus (+5 score, no tail growth, decays in 7 seconds).
   - 🛡️ **Shield Potion (Blue)**: Gives temporary invulnerability (10 seconds) to wall hits and tail crashes.
   - 🧪 **Shrink Potion (Purple)**: Reduces snake length by 3 segments (down to a minimum of 3) and adds 2 score. Decays in 8 seconds if not consumed.
3. **Sound System**:
   - An asynchronous sound generator that synthesizes retro arcade-like sound effects (beeps) on Windows without causing any frame lag.
4. **Visual Effects**:
   - Glowing neon color palettes with body segment gradients.
   - Floating particle explosion effects upon eating food or power-up expiration.
   - Smooth movement and pulsing text effects.
5. **Leaderboard**:
   - Local high-score tracking saved in `highscores.json`. Qualify for the top 5 to enter your name!

---

## ⌨️ Controls

| Key | Action |
|---|---|
| **W** / **Arrow Up** | Steer Snake Up |
| **S** / **Arrow Down** | Steer Snake Down |
| **A** / **Arrow Left** | Steer Snake Left |
| **D** / **Arrow Right** | Steer Snake Right |
| **Spacebar** | Pause / Resume |
| **Escape** | Go back to Menu / Exit |
| **Enter** | Restart (on Game Over screen) |

---

## 🚀 How to Run the Game

To launch the game, run the following command in your terminal from the game folder:

```powershell
python game.py
```
