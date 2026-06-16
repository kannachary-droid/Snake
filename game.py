import tkinter as tk
from tkinter import messagebox, simpledialog
import random
import json
import os
import threading
import time
import math

# Try importing winsound (Windows only). If not available, sound is disabled.
try:
    import winsound
    SOUNDS_AVAILABLE = True
except ImportError:
    SOUNDS_AVAILABLE = False

# Game Configuration Constants
GRID_SIZE = 25  # Size of grid cell in pixels
GRID_WIDTH = 32  # Number of grid cells horizontally (32 * 25 = 800px)
GRID_HEIGHT = 24  # Number of grid cells vertically (24 * 25 = 600px)
BASE_SPEED = 140  # Base delay in ms between updates
MIN_SPEED = 60  # Maximum speed (minimum delay in ms)

# Colors (Cyberpunk / Retro theme)
COLOR_BG = "#0d1117"          # Dark gray-blue grid background
COLOR_GRID = "#1b2330"        # Very subtle grid lines
COLOR_SNAKE_HEAD = "#00f2fe"  # Neon cyan
COLOR_SNAKE_BODY = "#4facfe"  # Neon blue
COLOR_SNAKE_SHIELD = "#e0c3fc"# Pastel lilac (invulnerable outline)
COLOR_SHIELD_GLOW = "#a18cd1" # Shield glow
COLOR_PORTAL_BORDER = "#f093fb"# Portal mode wrapping boundary glow

# Food properties
FOODS = {
    "apple": {
        "color": "#ff0844",      # Vivid red
        "leaf_color": "#00ff87",
        "points": 1,
        "grow": True,
        "duration": None,
        "name": "Apple"
    },
    "star": {
        "color": "#f1c40f",      # Gold
        "points": 5,
        "grow": False,
        "duration": 7,           # Depletes if not eaten in 7 seconds
        "name": "Golden Star"
    },
    "shield": {
        "color": "#00f2fe",      # Shield Blue
        "points": 2,
        "grow": True,
        "duration": 6,           # Depletes if not eaten in 6s
        "buff_duration": 10,     # Shield active for 10s
        "name": "Shield Barrier"
    },
    "shrink": {
        "color": "#9b59b6",      # Purple
        "points": 2,
        "grow": False,           # Doesn't grow, actually shrinks!
        "duration": 8,
        "name": "Shrink Potion"
    }
}


class SoundManager:
    """Handles synthesized retro sound effects using Windows winsound on a background thread."""
    def __init__(self):
        self.muted = False

    def play(self, sound_type):
        if not SOUNDS_AVAILABLE or self.muted:
            return
        # Run sound in background thread to prevent game lag
        threading.Thread(target=self._play_sound_thread, args=(sound_type,), daemon=True).start()

    def _play_sound_thread(self, sound_type):
        try:
            if sound_type == "eat_normal":
                winsound.Beep(600, 70)
                winsound.Beep(800, 90)
            elif sound_type == "eat_special":
                winsound.Beep(523, 60)
                winsound.Beep(659, 60)
                winsound.Beep(784, 80)
                winsound.Beep(1046, 120)
            elif sound_type == "shrink":
                winsound.Beep(900, 60)
                winsound.Beep(700, 60)
                winsound.Beep(500, 90)
            elif sound_type == "hurt":
                winsound.Beep(300, 100)
                winsound.Beep(150, 250)
            elif sound_type == "powerup_fade":
                winsound.Beep(400, 80)
                winsound.Beep(250, 120)
            elif sound_type == "highscore":
                # A quick retro victory tune
                for freq in [523, 659, 784, 1046]:
                    winsound.Beep(freq, 100)
                time.sleep(0.05)
                winsound.Beep(1046, 300)
            elif sound_type == "level_up":
                winsound.Beep(880, 80)
                winsound.Beep(988, 80)
                winsound.Beep(1046, 150)
        except Exception:
            pass  # Silent fail on any windows sound output issues


class ParticleSystem:
    """Manages eye-candy particles emitted on eating food or events."""
    def __init__(self, canvas):
        self.canvas = canvas
        self.particles = []

    def spawn(self, x, y, color, count=12):
        # Center of the cell
        cx = x * GRID_SIZE + GRID_SIZE // 2
        cy = y * GRID_SIZE + GRID_SIZE // 2
        
        for _ in range(count):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(2, 7)
            dx = math.cos(angle) * speed
            dy = math.sin(angle) * speed
            life = random.randint(15, 30)
            size = random.uniform(2, 6)
            
            # Create a small dot on canvas
            p_id = self.canvas.create_oval(
                cx - size, cy - size, cx + size, cy + size,
                fill=color, outline=""
            )
            self.particles.append({
                "id": p_id,
                "dx": dx,
                "dy": dy,
                "life": life,
                "max_life": life,
                "size": size,
                "cx": cx,
                "cy": cy
            })

    def update(self):
        still_alive = []
        for p in self.particles:
            p["cx"] += p["dx"]
            p["cy"] += p["dy"]
            p["dx"] *= 0.93  # Friction/decay
            p["dy"] *= 0.93
            p["life"] -= 1
            
            if p["life"] > 0:
                # Fade color representation (simple scale)
                # Recalculate size as it shrinks
                alpha = p["life"] / p["max_life"]
                new_size = p["size"] * alpha
                self.canvas.coords(
                    p["id"],
                    p["cx"] - new_size, p["cy"] - new_size,
                    p["cx"] + new_size, p["cy"] + new_size
                )
                still_alive.append(p)
            else:
                self.canvas.delete(p["id"])
        self.particles = still_alive

    def clear(self):
        for p in self.particles:
            self.canvas.delete(p["id"])
        self.particles = []


class SnakeGame:
    def __init__(self, root):
        self.root = root
        self.root.title("NEON SNAKE: CYBER ARCADE")
        self.root.resizable(False, False)
        
        # Configure app icon or fallback gracefully
        self.root.configure(bg=COLOR_BG)
        
        self.sound = SoundManager()
        self.highscores_file = "highscores.json"
        self.load_highscores()
        
        # Game State Variables
        self.state = "MENU"  # MENU, PLAYING, PAUSED, GAMEOVER, HIGHSCORES
        self.mode = "Classic"  # Classic, Portal, Obstacles
        self.score = 0
        self.level = 1
        
        # Snake representation: list of [x, y] coordinates. Head is index 0.
        self.snake = []
        self.direction = "Right"
        self.next_direction = "Right"
        
        # Foods active: list of dicts with {"type": ..., "pos": [x,y], "id": canvas_id, "spawn_time": ..., "text_id": timer_text_id}
        self.active_foods = []
        
        # Obstacles list for Obstacles mode
        self.obstacles = []
        self.obstacle_ids = []
        
        # Power-up Buff status
        self.shield_ticks = 0  # In game loops/ticks
        
        # Visual/Rendering handles
        self.grid_lines = []
        
        # Canvas dimensions
        self.width = GRID_WIDTH * GRID_SIZE
        self.height = GRID_HEIGHT * GRID_SIZE
        
        # Frame rate controller
        self.game_loop_id = None
        self.base_delay = BASE_SPEED
        
        self.create_widgets()
        self.show_menu()
        
        # Bind keys
        self.root.bind("<Key>", self.handle_key)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def create_widgets(self):
        # Top Dashboard Frame
        self.hud = tk.Frame(self.root, bg="#090d12", height=50)
        self.hud.pack(fill=tk.X)
        self.hud.pack_propagate(False)
        
        self.lbl_score = tk.Label(
            self.hud, text="SCORE: 000", font=("Consolas", 14, "bold"),
            bg="#090d12", fg=COLOR_SNAKE_HEAD
        )
        self.lbl_score.pack(side=tk.LEFT, padx=20)
        
        self.lbl_high = tk.Label(
            self.hud, text=f"HI-SCORE: {self.get_top_score()}", font=("Consolas", 14, "bold"),
            bg="#090d12", fg="#ff9f43"
        )
        self.lbl_high.pack(side=tk.LEFT, padx=20)
        
        self.lbl_level = tk.Label(
            self.hud, text="LEVEL: 1", font=("Consolas", 14, "bold"),
            bg="#090d12", fg="#00ff87"
        )
        self.lbl_level.pack(side=tk.LEFT, padx=20)

        # Buff status display
        self.lbl_buff = tk.Label(
            self.hud, text="", font=("Consolas", 12, "italic"),
            bg="#090d12", fg=COLOR_SNAKE_SHIELD
        )
        self.lbl_buff.pack(side=tk.RIGHT, padx=20)

        # Mute button
        self.btn_mute = tk.Button(
            self.hud, text="🔊 Sound On", font=("Consolas", 10, "bold"),
            bg="#1b2330", fg="#ffffff", activebackground="#2a3b50", activeforeground="#ffffff",
            bd=0, relief=tk.FLAT, padx=10, command=self.toggle_mute
        )
        self.btn_mute.pack(side=tk.RIGHT, padx=10, pady=10)

        # Main Canvas Area
        self.canvas = tk.Canvas(
            self.root, width=self.width, height=self.height,
            bg=COLOR_BG, highlightthickness=0
        )
        self.canvas.pack()
        
        # Instantiate Particle System
        self.particles = ParticleSystem(self.canvas)

    def toggle_mute(self):
        self.sound.muted = not self.sound.muted
        if self.sound.muted:
            self.btn_mute.config(text="🔇 Muted", bg="#3a1c1c")
        else:
            self.btn_mute.config(text="🔊 Sound On", bg="#1b2330")

    def load_highscores(self):
        if os.path.exists(self.highscores_file):
            try:
                with open(self.highscores_file, 'r') as f:
                    self.highscores = json.load(f)
            except Exception:
                self.highscores = [{"name": "Cyborg", "score": 50}, {"name": "NeonCoder", "score": 30}]
        else:
            self.highscores = [
                {"name": "Cyborg", "score": 50},
                {"name": "GridRunner", "score": 30},
                {"name": "RetroKid", "score": 15}
            ]
            self.save_highscores()

    def save_highscores(self):
        try:
            with open(self.highscores_file, 'w') as f:
                json.dump(self.highscores, f)
        except Exception:
            pass

    def get_top_score(self):
        if self.highscores:
            return max(item["score"] for item in self.highscores)
        return 0

    def draw_grid(self):
        self.clear_grid()
        # Subtly draw background grid dots or dashes
        for x in range(1, GRID_WIDTH):
            line = self.canvas.create_line(
                x * GRID_SIZE, 0, x * GRID_SIZE, self.height,
                fill=COLOR_GRID, dash=(2, 8)
            )
            self.grid_lines.append(line)
        for y in range(1, GRID_HEIGHT):
            line = self.canvas.create_line(
                0, y * GRID_SIZE, self.width, y * GRID_SIZE,
                fill=COLOR_GRID, dash=(2, 8)
            )
            self.grid_lines.append(line)

    def clear_grid(self):
        for line in self.grid_lines:
            self.canvas.delete(line)
        self.grid_lines = []

    # ========================== GAME SCREENS ==========================

    def clear_canvas(self):
        self.canvas.delete("all")
        self.active_foods = []
        self.obstacle_ids = []
        self.particles.clear()

    def show_menu(self):
        self.state = "MENU"
        self.clear_canvas()
        self.draw_grid()
        
        # Cyberpunk Glowing Title
        self.canvas.create_text(
            self.width // 2, 120,
            text="⚡ NEON SNAKE ⚡",
            font=("Consolas", 38, "bold"),
            fill=COLOR_SNAKE_HEAD,
            tags="title"
        )
        self.canvas.create_text(
            self.width // 2, 160,
            text="CHOOSE YOUR GAME MODE",
            font=("Consolas", 12, "bold"),
            fill="#a18cd1"
        )

        # Mode Selection Buttons (drawn manually on Canvas for styling control)
        modes = [
            ("CLASSIC MODE", "Standard arena, wall crash is lethal", 230, "Classic"),
            ("PORTAL MODE", "Walls are wrapped! Screen borders map around", 310, "Portal"),
            ("OBSTACLES MODE", "Random wall hazards spawn as you level up", 390, "Obstacles")
        ]
        
        for name, desc, y, mode_val in modes:
            # Button BG
            btn_tag = f"btn_{mode_val}"
            bg_id = self.canvas.create_rectangle(
                self.width // 2 - 220, y, self.width // 2 + 220, y + 55,
                fill="#161f2e", outline="#2a3b50", width=2,
                tags=(btn_tag, "menu_btn")
            )
            # Text
            text_id = self.canvas.create_text(
                self.width // 2, y + 18,
                text=name, font=("Consolas", 15, "bold"), fill="#00ff87",
                tags=(btn_tag, "menu_btn")
            )
            # Desc
            desc_id = self.canvas.create_text(
                self.width // 2, y + 38,
                text=desc, font=("Consolas", 9), fill="#7e8a9b",
                tags=(btn_tag, "menu_btn")
            )
            
            # Hover bindings
            self.canvas.tag_bind(btn_tag, "<Enter>", lambda e, bt=btn_tag: self.on_btn_hover(bt, True))
            self.canvas.tag_bind(btn_tag, "<Leave>", lambda e, bt=btn_tag: self.on_btn_hover(bt, False))
            self.canvas.tag_bind(btn_tag, "<Button-1>", lambda e, mv=mode_val: self.start_game(mv))

        # High score button & controls manual
        btn_hs_tag = "btn_highscores"
        self.canvas.create_rectangle(
            self.width // 2 - 120, 480, self.width // 2 + 120, 520,
            fill="#090d12", outline="#ff9f43", width=1, tags=(btn_hs_tag, "menu_btn")
        )
        self.canvas.create_text(
            self.width // 2, 500,
            text="🏆 LEADERBOARD", font=("Consolas", 12, "bold"), fill="#ff9f43",
            tags=(btn_hs_tag, "menu_btn")
        )
        self.canvas.tag_bind(btn_hs_tag, "<Enter>", lambda e: self.canvas.itemconfig(btn_hs_tag, outline="#f1c40f"))
        self.canvas.tag_bind(btn_hs_tag, "<Leave>", lambda e: self.canvas.itemconfig(btn_hs_tag, outline="#ff9f43"))
        self.canvas.tag_bind(btn_hs_tag, "<Button-1>", lambda e: self.show_highscores())

        # Controls info footer
        self.canvas.create_text(
            self.width // 2, 570,
            text="[W,A,S,D / Arrows] steer snake  •  [SPACE] pause  •  [ESC] return to menu",
            font=("Consolas", 9), fill="#57606f"
        )

    def on_btn_hover(self, tag, is_hover):
        if is_hover:
            self.canvas.itemconfig(tag, fill="#24334a", outline=COLOR_SNAKE_HEAD)
        else:
            self.canvas.itemconfig(tag, fill="#161f2e", outline="#2a3b50")

    def show_highscores(self):
        self.state = "HIGHSCORES"
        self.clear_canvas()
        self.draw_grid()

        self.canvas.create_text(
            self.width // 2, 100,
            text="🏆 ARCADE HALL OF FAME 🏆",
            font=("Consolas", 26, "bold"),
            fill="#ff9f43"
        )

        y = 180
        for idx, entry in enumerate(sorted(self.highscores, key=lambda x: x["score"], reverse=True)[:5]):
            rank = idx + 1
            name = entry["name"]
            score = entry["score"]
            color = "#00ff87" if rank == 1 else "#00f2fe" if rank == 2 else "#ffffff"
            
            # Draw row background
            self.canvas.create_rectangle(
                self.width // 2 - 200, y - 20, self.width // 2 + 200, y + 20,
                fill="#161f2e", outline="#2a3b50", width=1
            )
            # Rank & Name
            self.canvas.create_text(
                self.width // 2 - 160, y,
                text=f"#{rank}  {name}", font=("Consolas", 14, "bold"), fill=color, anchor=tk.W
            )
            # Score
            self.canvas.create_text(
                self.width // 2 + 160, y,
                text=f"{score:03d} PTS", font=("Consolas", 14, "bold"), fill="#ff9f43", anchor=tk.E
            )
            y += 55

        # Return Button
        btn_back = "btn_back"
        self.canvas.create_rectangle(
            self.width // 2 - 100, 480, self.width // 2 + 100, 520,
            fill="#161f2e", outline="#ff0844", width=1, tags=(btn_back, "back_btn")
        )
        self.canvas.create_text(
            self.width // 2, 500,
            text="BACK TO MENU", font=("Consolas", 12, "bold"), fill="#ff0844",
            tags=(btn_back, "back_btn")
        )
        self.canvas.tag_bind(btn_back, "<Enter>", lambda e: self.canvas.itemconfig(btn_back, fill="#2c1a24", outline="#ff4757"))
        self.canvas.tag_bind(btn_back, "<Leave>", lambda e: self.canvas.itemconfig(btn_back, fill="#161f2e", outline="#ff0844"))
        self.canvas.tag_bind(btn_back, "<Button-1>", lambda e: self.show_menu())

    def start_game(self, mode):
        self.mode = mode
        self.state = "PLAYING"
        self.score = 0
        self.level = 1
        self.base_delay = BASE_SPEED
        self.shield_ticks = 0
        self.direction = "Right"
        self.next_direction = "Right"
        
        # Clear existing loops
        if self.game_loop_id:
            self.root.after_cancel(self.game_loop_id)
            self.game_loop_id = None
            
        self.clear_canvas()
        self.draw_grid()
        self.update_hud()
        
        # Initialize Snake (Center of the screen, length 4)
        start_x = GRID_WIDTH // 2
        start_y = GRID_HEIGHT // 2
        self.snake = [
            [start_x, start_y],
            [start_x - 1, start_y],
            [start_x - 2, start_y],
            [start_x - 3, start_y]
        ]
        
        # Reset obstacles
        self.obstacles = []
        if self.mode == "Obstacles":
            self.spawn_obstacles()

        # Spawn initial food
        self.spawn_food("apple")
        
        # Start game loop
        self.game_loop()

    # ========================== GAME CORE ENGINE ==========================

    def spawn_obstacles(self):
        # Delete old obstacles from canvas
        for obs_id in self.obstacle_ids:
            self.canvas.delete(obs_id)
        self.obstacle_ids = []
        self.obstacles = []
        
        # Number of obstacles scales with level
        num_obstacles = 4 + (self.level * 2)
        
        # Draw neon barrier walls
        for _ in range(num_obstacles):
            # Try to place a horizontal or vertical barrier of length 2-3
            placed = False
            attempts = 0
            while not placed and attempts < 100:
                attempts += 1
                length = random.randint(2, 3)
                is_horiz = random.choice([True, False])
                x = random.randint(3, GRID_WIDTH - 4)
                y = random.randint(3, GRID_HEIGHT - 4)
                
                # Verify cells don't block the snake's starting center area
                safe = True
                temp_cells = []
                for i in range(length):
                    cx = x + i if is_horiz else x
                    cy = y if is_horiz else y + i
                    # Don't place close to the middle center where snake spawns
                    if abs(cx - GRID_WIDTH // 2) < 5 and abs(cy - GRID_HEIGHT // 2) < 5:
                        safe = False
                        break
                    # Keep clear of borders slightly
                    if cx >= GRID_WIDTH or cy >= GRID_HEIGHT:
                        safe = False
                        break
                    temp_cells.append([cx, cy])
                
                if safe:
                    for cell in temp_cells:
                        self.obstacles.append(cell)
                        # Draw neon warning obstacle wall
                        px_x = cell[0] * GRID_SIZE
                        px_y = cell[1] * GRID_SIZE
                        obs_id = self.canvas.create_rectangle(
                            px_x + 1, px_y + 1, px_x + GRID_SIZE - 1, px_y + GRID_SIZE - 1,
                            fill="#3d3d3d", outline="#ff5252", width=2
                        )
                        self.obstacle_ids.append(obs_id)
                    placed = True

    def spawn_food(self, food_type):
        # Find a free spot on the board
        attempts = 0
        while attempts < 300:
            attempts += 1
            x = random.randint(1, GRID_WIDTH - 2)
            y = random.randint(1, GRID_HEIGHT - 2)
            
            # Check collisions
            in_snake = [x, y] in self.snake
            in_obstacles = [x, y] in self.obstacles
            in_foods = any(f["pos"] == [x, y] for f in self.active_foods)
            
            if not in_snake and not in_obstacles and not in_foods:
                # Place food
                self.create_food_element(food_type, x, y)
                break

    def create_food_element(self, food_type, x, y):
        f_info = FOODS[food_type]
        px_x = x * GRID_SIZE
        px_y = y * GRID_SIZE
        
        # Render visual object
        obj_id = None
        if food_type == "apple":
            # Red Apple with green leaf
            obj_id = self.canvas.create_oval(
                px_x + 3, px_y + 3, px_x + GRID_SIZE - 3, px_y + GRID_SIZE - 3,
                fill=f_info["color"], outline=""
            )
            # leaf
            leaf = self.canvas.create_rectangle(
                px_x + GRID_SIZE//2, px_y + 1, px_x + GRID_SIZE//2 + 3, px_y + 4,
                fill=f_info["leaf_color"], outline=""
            )
            # Group them by using a tag or saving list
            # For simplicity, we just delete leaf via tag or bind it to obj_id
            self.canvas.itemconfig(leaf, tags=f"food_leaf_{x}_{y}")
        elif food_type == "star":
            # Golden Diamond / Star
            mid_x = px_x + GRID_SIZE // 2
            mid_y = px_y + GRID_SIZE // 2
            obj_id = self.canvas.create_polygon(
                mid_x, px_y + 2,
                px_x + GRID_SIZE - 2, mid_y,
                mid_x, px_y + GRID_SIZE - 2,
                px_x + 2, mid_y,
                fill=f_info["color"], outline="#ffffff", width=1
            )
        elif food_type == "shield":
            # Blue glowing capsule
            obj_id = self.canvas.create_oval(
                px_x + 4, px_y + 4, px_x + GRID_SIZE - 4, px_y + GRID_SIZE - 4,
                fill=f_info["color"], outline="#ffffff", width=2
            )
        elif food_type == "shrink":
            # Purple potion
            mid_x = px_x + GRID_SIZE // 2
            obj_id = self.canvas.create_polygon(
                mid_x, px_y + 4,
                px_x + GRID_SIZE - 5, px_y + GRID_SIZE - 4,
                px_x + 5, px_y + GRID_SIZE - 4,
                fill=f_info["color"], outline="#e0aaff", width=1
            )
            
        # Add Timer Text overlay if it decays
        text_id = None
        if f_info["duration"] is not None:
            text_id = self.canvas.create_text(
                px_x + GRID_SIZE//2, px_y + GRID_SIZE//2,
                text=str(f_info["duration"]), font=("Consolas", 8, "bold"), fill="#090d12"
            )

        self.active_foods.append({
            "type": food_type,
            "pos": [x, y],
            "id": obj_id,
            "leaf_tag": f"food_leaf_{x}_{y}" if food_type == "apple" else None,
            "text_id": text_id,
            "timer": f_info["duration"],
            "spawn_time": time.time()
        })

    def handle_key(self, event):
        key = event.keysym
        
        # Global screens exit
        if key == "Escape":
            if self.state in ["PLAYING", "PAUSED", "GAMEOVER", "HIGHSCORES"]:
                self.sound.play("powerup_fade")
                self.show_menu()
                return

        if self.state == "PLAYING":
            # Navigation direction filtering (prevent 180 degree instant reversal crashes)
            if key in ["w", "Up", "W"] and self.direction != "Down":
                self.next_direction = "Up"
            elif key in ["s", "Down", "S"] and self.direction != "Up":
                self.next_direction = "Down"
            elif key in ["a", "Left", "A"] and self.direction != "Right":
                self.next_direction = "Left"
            elif key in ["d", "Right", "D"] and self.direction != "Left":
                self.next_direction = "Right"
            elif key in ["space", "spacebar", "Space"]:
                self.pause_game()
                
        elif self.state == "PAUSED":
            if key in ["space", "spacebar", "Space"]:
                self.resume_game()
                
        elif self.state == "GAMEOVER":
            if key in ["Return", "space"]:
                self.start_game(self.mode)

    def pause_game(self):
        self.state = "PAUSED"
        # Render a nice semi-transparent black overlay
        self.canvas.create_rectangle(
            0, 0, self.width, self.height,
            fill="#090d12", stipple="gray50", tags="pause_overlay"
        )
        self.canvas.create_text(
            self.width // 2, self.height // 2 - 20,
            text="GAME PAUSED", font=("Consolas", 28, "bold"), fill=COLOR_SNAKE_HEAD,
            tags="pause_overlay"
        )
        self.canvas.create_text(
            self.width // 2, self.height // 2 + 25,
            text="Press SPACE to Resume\nPress ESC for Main Menu", font=("Consolas", 12), fill="#7e8a9b",
            justify=tk.CENTER, tags="pause_overlay"
        )
        self.sound.play("powerup_fade")

    def resume_game(self):
        self.state = "PLAYING"
        self.canvas.delete("pause_overlay")
        self.sound.play("level_up")
        self.game_loop()

    # ========================== MAIN GAME LOOP ==========================

    def game_loop(self):
        if self.state != "PLAYING":
            return
            
        # 1. Update Direction
        self.direction = self.next_direction
        
        # 2. Compute next head position
        head = self.snake[0]
        dx, dy = 0, 0
        if self.direction == "Up":
            dy = -1
        elif self.direction == "Down":
            dy = 1
        elif self.direction == "Left":
            dx = -1
        elif self.direction == "Right":
            dx = 1
            
        new_head = [head[0] + dx, head[1] + dy]
        
        # 3. Handle Portal wrapping or Boundary checks
        collision_death = False
        is_shielded = (self.shield_ticks > 0)
        
        if self.mode == "Portal":
            # Wraparound
            if new_head[0] < 0:
                new_head[0] = GRID_WIDTH - 1
            elif new_head[0] >= GRID_WIDTH:
                new_head[0] = 0
                
            if new_head[1] < 0:
                new_head[1] = GRID_HEIGHT - 1
            elif new_head[1] >= GRID_HEIGHT:
                new_head[1] = 0
        else:
            # Classic / Obstacles: Boundaries are lethal
            if (new_head[0] < 0 or new_head[0] >= GRID_WIDTH or
                new_head[1] < 0 or new_head[1] >= GRID_HEIGHT):
                if is_shielded:
                    # Bounce/wrap back to avoid instant death
                    if new_head[0] < 0: new_head[0] = GRID_WIDTH - 1
                    elif new_head[0] >= GRID_WIDTH: new_head[0] = 0
                    if new_head[1] < 0: new_head[1] = GRID_HEIGHT - 1
                    elif new_head[1] >= GRID_HEIGHT: new_head[1] = 0
                    # Consume some shield duration as penalty
                    self.shield_ticks = max(0, self.shield_ticks - 25)
                    self.sound.play("level_up")
                else:
                    collision_death = True

        # Check obstacle collisions (Obstacles mode)
        if not collision_death and self.mode == "Obstacles":
            if new_head in self.obstacles:
                if is_shielded:
                    # Break the obstacle and absorb
                    self.obstacles.remove(new_head)
                    self.redraw_obstacles()
                    self.shield_ticks = max(0, self.shield_ticks - 30)
                    self.sound.play("shrink")
                else:
                    collision_death = True

        # Check self-collision
        if not collision_death:
            # Tail collision check (exclude the very end segment since it moves away)
            if new_head in self.snake[:-1]:
                if is_shielded:
                    # Flicker effect & sound, but no death
                    self.shield_ticks = max(0, self.shield_ticks - 15)
                    self.sound.play("shrink")
                else:
                    collision_death = True
                    
        if collision_death:
            self.game_over()
            return
            
        # Insert new head
        self.snake.insert(0, new_head)
        
        # 4. Check food consumption
        eaten_food_idx = -1
        for idx, food in enumerate(self.active_foods):
            if new_head == food["pos"]:
                eaten_food_idx = idx
                break
                
        if eaten_food_idx != -1:
            # Eat!
            food = self.active_foods[eaten_food_idx]
            self.handle_eat_food(food)
            # Remove food elements
            self.canvas.delete(food["id"])
            if food["leaf_tag"]:
                self.canvas.delete(food["leaf_tag"])
            if food["text_id"]:
                self.canvas.delete(food["text_id"])
            self.active_foods.pop(eaten_food_idx)
            
            # Spawn replacement food
            self.spawn_food("apple")
            
            # Spawn random rare food with increasing probability
            self.roll_for_special_foods()
        else:
            # Move forward: remove tail segment
            self.snake.pop()

        # 5. Process decaying/expiring foods and powerup timers
        self.update_timers()
        
        # 6. Particle system steps
        self.particles.update()

        # 7. Render everything
        self.render_game()
        
        # 8. Loop schedule based on dynamic game speed (faster levels = less delay)
        current_delay = max(MIN_SPEED, self.base_delay - (self.level - 1) * 8)
        self.game_loop_id = self.root.after(current_delay, self.game_loop)

    def handle_eat_food(self, food):
        f_type = food["type"]
        f_info = FOODS[f_type]
        
        # Score update
        self.score += f_info["points"]
        
        # Play feedback sound
        if f_type == "apple":
            self.sound.play("eat_normal")
        else:
            self.sound.play("eat_special")
            
        # Particles
        self.particles.spawn(food["pos"][0], food["pos"][1], f_info["color"])
        
        # Shrink mechanic
        if f_type == "shrink":
            self.sound.play("shrink")
            shrink_len = max(3, len(self.snake) - 3)
            # Remove segments from tail
            self.snake = self.snake[:shrink_len]
            
        # Shield Buff setup
        if f_type == "shield":
            # Apply shield duration in game loop ticks
            self.shield_ticks = 80
            
        # Grow check (Golden Star and Shrink do not grow the snake)
        if not f_info["grow"]:
            # If the food says DO NOT GROW, we remove the extra segment that was added in game_loop
            self.snake.pop()
            
        # Check level up (every 10 points)
        new_level = (self.score // 10) + 1
        if new_level > self.level:
            self.level = new_level
            self.sound.play("level_up")
            if self.mode == "Obstacles":
                self.spawn_obstacles()
                
        self.update_hud()

    def roll_for_special_foods(self):
        # We only allow one special food on the board at a time to prevent clutter
        has_special = any(f["type"] != "apple" for f in self.active_foods)
        if not has_special:
            chance = random.random()
            if chance < 0.15:  # 15% chance to spawn special food
                special_types = ["star", "shield", "shrink"]
                chosen = random.choice(special_types)
                self.spawn_food(chosen)

    def update_timers(self):
        # Update decaying food timers
        still_active = []
        for food in self.active_foods:
            if food["timer"] is not None:
                # We decrease timer based on actual elapsed time (in seconds)
                elapsed = time.time() - food["spawn_time"]
                max_duration = FOODS[food["type"]]["duration"]
                remaining = int(max_duration - elapsed)
                
                if remaining <= 0:
                    # Expired: delete visual elements
                    self.canvas.delete(food["id"])
                    if food["text_id"]:
                        self.canvas.delete(food["text_id"])
                    self.sound.play("powerup_fade")
                    # spawn spark particles at position
                    self.particles.spawn(food["pos"][0], food["pos"][1], "#4b5563", count=5)
                else:
                    food["timer"] = remaining
                    # Update text label
                    if food["text_id"]:
                        self.canvas.itemconfig(food["text_id"], text=str(remaining))
                    still_active.append(food)
            else:
                still_active.append(food)
        self.active_foods = still_active

        # Update snake active buff
        if self.shield_ticks > 0:
            self.shield_ticks -= 1
            seconds_left = max(0, math.ceil(self.shield_ticks * 0.1)) # approximation
            self.lbl_buff.config(text=f"SHIELD ACTIVE ({seconds_left}s)")
        else:
            self.lbl_buff.config(text="")

    def update_hud(self):
        self.lbl_score.config(text=f"SCORE: {self.score:03d}")
        self.lbl_level.config(text=f"LEVEL: {self.level}")
        self.lbl_high.config(text=f"HI-SCORE: {self.get_top_score()}")

    def redraw_obstacles(self):
        # Clear old and redraw remaining obstacles
        for obs_id in self.obstacle_ids:
            self.canvas.delete(obs_id)
        self.obstacle_ids = []
        
        for cell in self.obstacles:
            px_x = cell[0] * GRID_SIZE
            px_y = cell[1] * GRID_SIZE
            obs_id = self.canvas.create_rectangle(
                px_x + 1, px_y + 1, px_x + GRID_SIZE - 1, px_y + GRID_SIZE - 1,
                fill="#3d3d3d", outline="#ff5252", width=2
            )
            self.obstacle_ids.append(obs_id)

    # ========================== DRAWING & RENDERING ==========================

    def render_game(self):
        # Clear previous snake body rendering tags
        self.canvas.delete("snake")
        self.canvas.delete("portal_border")
        
        # If in portal mode, draw a subtle glowing border around the frame
        if self.mode == "Portal":
            self.canvas.create_rectangle(
                2, 2, self.width - 2, self.height - 2,
                outline=COLOR_PORTAL_BORDER, width=2, tags="portal_border"
            )

        is_shielded = (self.shield_ticks > 0)

        # Draw Snake body segments
        # We iterate backwards to draw head last (on top)
        for idx, segment in enumerate(reversed(self.snake)):
            orig_idx = len(self.snake) - 1 - idx
            x, y = segment[0] * GRID_SIZE, segment[1] * GRID_SIZE
            
            if orig_idx == 0:
                # Snake Head
                head_color = COLOR_SNAKE_HEAD
                # Draw rounded head circle
                self.canvas.create_oval(
                    x + 1, y + 1, x + GRID_SIZE - 1, y + GRID_SIZE - 1,
                    fill=head_color, outline="", tags="snake"
                )
                
                # Draw small eyes looking at current direction
                eye_size = 3
                if self.direction == "Right":
                    self.canvas.create_oval(x + 16, y + 6, x + 16 + eye_size, y + 6 + eye_size, fill="#000000", tags="snake")
                    self.canvas.create_oval(x + 16, y + 16, x + 16 + eye_size, y + 16 + eye_size, fill="#000000", tags="snake")
                elif self.direction == "Left":
                    self.canvas.create_oval(x + 6, y + 6, x + 6 + eye_size, y + 6 + eye_size, fill="#000000", tags="snake")
                    self.canvas.create_oval(x + 6, y + 16, x + 6 + eye_size, y + 16 + eye_size, fill="#000000", tags="snake")
                elif self.direction == "Up":
                    self.canvas.create_oval(x + 6, y + 6, x + 6 + eye_size, y + 6 + eye_size, fill="#000000", tags="snake")
                    self.canvas.create_oval(x + 16, y + 6, x + 16 + eye_size, y + 6 + eye_size, fill="#000000", tags="snake")
                elif self.direction == "Down":
                    self.canvas.create_oval(x + 6, y + 16, x + 6 + eye_size, y + 16 + eye_size, fill="#000000", tags="snake")
                    self.canvas.create_oval(x + 16, y + 16, x + 16 + eye_size, y + 16 + eye_size, fill="#000000", tags="snake")
                    
                # If shielded, draw neon shield boundary
                if is_shielded:
                    self.canvas.create_oval(
                        x - 3, y - 3, x + GRID_SIZE + 3, y + GRID_SIZE + 3,
                        outline=COLOR_SNAKE_SHIELD, width=2, tags="snake"
                    )
            else:
                # Body Segments
                # Generate custom gradient color down the body
                ratio = orig_idx / len(self.snake)
                r = int(0 + ratio * 138)
                g = int(242 + ratio * (-199))
                b = int(254 + ratio * (-28))
                color_hex = f"#{r:02x}{g:02x}{b:02x}"
                
                # Rounded rectangles for body segments
                self.canvas.create_rectangle(
                    x + 2, y + 2, x + GRID_SIZE - 2, y + GRID_SIZE - 2,
                    fill=color_hex, outline="", tags="snake"
                )
                
                if is_shielded:
                    # body segment glowing borders
                    self.canvas.create_rectangle(
                        x, y, x + GRID_SIZE, y + GRID_SIZE,
                        outline=COLOR_SHIELD_GLOW, width=1, tags="snake"
                    )

    # ========================== GAME OVER / LEADERBOARD ==========================

    def game_over(self):
        self.state = "GAMEOVER"
        self.sound.play("hurt")
        
        # Red flashing screen overlay
        self.canvas.create_rectangle(
            0, 0, self.width, self.height,
            fill="#7f1d1d", stipple="gray25", tags="gameover_overlay"
        )
        
        self.canvas.create_text(
            self.width // 2, self.height // 2 - 60,
            text="SYSTEM FAILURE", font=("Consolas", 36, "bold"), fill="#ff4757",
            tags="gameover_overlay"
        )
        self.canvas.create_text(
            self.width // 2, self.height // 2 - 10,
            text=f"FINAL SCORE: {self.score:03d} PTS  •  LEVEL {self.level}",
            font=("Consolas", 16, "bold"), fill="#ffffff",
            tags="gameover_overlay"
        )

        # Check if score qualifies for leaderboard
        qualifies = len(self.highscores) < 5 or self.score > min(item["score"] for item in self.highscores)
        
        if qualifies:
            # Run name prompt after a tiny delay so Tkinter window rendering finishes
            self.root.after(100, self.prompt_highscore_name)
        else:
            self.canvas.create_text(
                self.width // 2, self.height // 2 + 50,
                text="Press ENTER / SPACE to restart\nPress ESC for Main Menu",
                font=("Consolas", 12), fill="#a4b0be", justify=tk.CENTER,
                tags="gameover_overlay"
            )

    def prompt_highscore_name(self):
        self.sound.play("highscore")
        
        # Modal dialog prompt
        name = simpledialog.askstring(
            "NEW HIGH SCORE!",
            f"Spectacular! You scored {self.score} points.\nEnter your runner name:",
            parent=self.root
        )
        
        if not name or name.strip() == "":
            name = "Player 1"
        else:
            name = name.strip()[:10]  # Max 10 chars
            
        # Insert high score
        self.highscores.append({"name": name, "score": self.score})
        # Keep only top 5 scores
        self.highscores = sorted(self.highscores, key=lambda x: x["score"], reverse=True)[:5]
        self.save_highscores()
        
        # Show leaderboard screen
        self.show_highscores()

    def on_close(self):
        # Cancel any pending after loops to avoid background thread error on exit
        if self.game_loop_id:
            self.root.after_cancel(self.game_loop_id)
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    game = SnakeGame(root)
    root.mainloop()
