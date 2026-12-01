import time
import numpy as np
import matplotlib
matplotlib.use("TkAgg")  # Must come before importing pyplot
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
from matplotlib.collections import LineCollection
from matplotlib.widgets import Slider, Button
from matplotlib.animation import FuncAnimation
from scipy.signal import convolve2d

# --- State Definitions ---
EMPTY = 0        # Barren soil
COTTON = 1       # Prey (stationary crop; regrows only in Coexistence)
BOLL_WEEVIL = 2  # Predator (mobile via local walking dispersal)
BUFFER = 3       # Impermeable non-host / fallow / trap border

# --- Fixed Research-Calibrated Daily Probabilities (1 step = 1 day) ---
# Independent neighbor roll rule: P(event | n neighbors) = 1 - (1 - p)^n
P_ATTACK_NB = 0.33  # 33% chance per adjacent weevil (1 weevil = 33%, 3-weevil front = 70%, 8 = 96%)
P_REPRODUCE = 0.35  # 35% chance destroyed cotton spawns a new weevil (Curry et al. 1980)
P_STARVE = 0.09     # Flat 9% daily natural mortality for every weevil (~11.1 day avg lifespan, Showler 2008)
P_MOVE = 0.50       # 50% daily chance a surviving weevil walks into an adjacent EMPTY cell
P_JUMP_VAL = 0.005  # Pre-determined flight-breach probability when Buffer Jump toggle is ON

# --- Scenario Registry & Resolution Constraints ---
SCENARIOS = [
    "Overconsumption",
    "Coexistence",
    "Extinction",
]
RESOLUTIONS = [2, 10, 100]
DEFAULT_SPEEDS = {2: 1.0, 10: 5.0, 100: 25.0}

# Minimum resolution required for a scenario to remain stable across repeated trials
MIN_RES_FOR_SCENARIO = {
    "Overconsumption": 2,
    "Coexistence": 100,    # Collapses at 2x2 (0/10 trials) and unstable at 10x10 (1/10 trials)
    "Extinction": 2,
}

# Per-neighbor cotton regrowth probability per scenario
SCENARIO_GROW_NB = {
    "Overconsumption": 0.000,
    "Coexistence": 0.095,
    "Extinction": 0.000,
}

controls = {
    "P_GROW_NB": 0.000,  # Set automatically by scenario
    "SPEED": 1.0,        # Simulated days per real second
}

MAX_HISTORY = 1000
JUMP_RADIUS = 6

current_scenario = "Overconsumption"
current_res = 2
use_buffer = True
use_jump = False
is_paused = False
current_step = 0
grid_lines = None

last_tick = time.perf_counter()
day_accumulator = 0.0

# --- Convolution Kernels ---
MOORE_KERNEL = np.array([[1, 1, 1],
                         [1, 0, 1],
                         [1, 1, 1]], dtype=int)

def make_jump_kernel(radius):
    """Ring kernel covering distances 2..radius (excludes immediate Moore neighbors)."""
    size = 2 * radius + 1
    k = np.ones((size, size), dtype=int)
    k[radius - 1 : radius + 2, radius - 1 : radius + 2] = 0
    return k

JUMP_KERNEL = make_jump_kernel(JUMP_RADIUS)

# --- Grid Builder ---
def build_grid(res, scenario, with_buffer):
    """Constructs the initial grid for the chosen resolution, scenario, and buffer mode."""
    if res == 2:
        if scenario == "Extinction":
            core = np.array([[COTTON,      BOLL_WEEVIL],
                             [BOLL_WEEVIL, EMPTY]], dtype=np.uint8)
        else:  # Overconsumption
            core = np.array([[COTTON, BOLL_WEEVIL],
                             [EMPTY,  COTTON]], dtype=np.uint8)

        if with_buffer:
            g = np.full((4, 4), BUFFER, dtype=np.uint8)
            g[1:3, 1:3] = core
            return g
        return core

    # Reproducible seeded layout for 10x10 and 100x100
    rng = np.random.default_rng(42)

    if scenario == "Overconsumption":
        g = np.full((res, res), COTTON, dtype=np.uint8)
    elif scenario == "Coexistence":
        rolls = rng.random((res, res))
        g = np.full((res, res), EMPTY, dtype=np.uint8)
        g[rolls < 0.55] = COTTON
        g[(rolls >= 0.55) & (rolls < 0.65)] = BOLL_WEEVIL
    else:  # Extinction: heavy predator overabundance collapses both species
        rolls = rng.random((res, res))
        g = np.full((res, res), EMPTY, dtype=np.uint8)
        g[rolls < 0.25] = COTTON
        g[(rolls >= 0.25) & (rolls < 0.90)] = BOLL_WEEVIL

    if with_buffer:
        g[0, :] = BUFFER
        g[-1, :] = BUFFER
        g[:, 0] = BUFFER
        g[:, -1] = BUFFER
        strip_w = max(1, res // 20)
        mid = res // 2
        g[:, mid - strip_w // 2 : mid - strip_w // 2 + strip_w] = BUFFER

    if scenario == "Overconsumption":
        seed_col = max(2, res // 4) if with_buffer else res // 2
        seed_row = res // 2
        if res == 10:
            g[seed_row - 1 : seed_row + 1, seed_col] = BOLL_WEEVIL
        else:
            # 3x3 outbreak cluster prevents immediate single-insect die-out
            g[seed_row - 1 : seed_row + 2, seed_col - 1 : seed_col + 2] = BOLL_WEEVIL

    return g

# --- Simplified Non-Delay CA Logic (Independent Neighbor Rolls) ---
def count_neighbors(current_grid, state, kernel=MOORE_KERNEL):
    binary = (current_grid == state).astype(int)
    return convolve2d(binary, kernel, mode="same", boundary="fill", fillvalue=0)

_MOORE_OFFSETS = np.array([
    [-1, -1], [-1, 0], [-1, 1],
    [ 0, -1],          [ 0, 1],
    [ 1, -1], [ 1, 0], [ 1, 1],
], dtype=int)

def diffuse_weevils(current_grid, p_move=P_MOVE):
    """Memoryless local walking dispersal: each weevil tries one step into an adjacent EMPTY cell."""
    rows, cols = current_grid.shape
    new_grid = current_grid.copy()
    w_coords = np.argwhere(current_grid == BOLL_WEEVIL)
    n = len(w_coords)
    if n == 0:
        return new_grid

    movers = w_coords[np.random.rand(n) < p_move]
    if len(movers) == 0:
        return new_grid

    np.random.shuffle(movers)
    choices = _MOORE_OFFSETS[np.random.randint(0, 8, size=len(movers))]
    for (r, c), (dr, dc) in zip(movers, choices):
        nr, nc = r + dr, c + dc
        # BUFFER and occupied cells block walking dispersal
        if 0 <= nr < rows and 0 <= nc < cols and new_grid[nr, nc] == EMPTY:
            new_grid[nr, nc] = BOLL_WEEVIL
            new_grid[r, c] = EMPTY
    return new_grid

def update_grid(current_grid):
    """Memoryless (non-delay) t -> t+1 update using independent per-neighbor probabilities."""
    new_grid = current_grid.copy()
    shape = current_grid.shape

    cotton_nb = count_neighbors(current_grid, COTTON)
    weevil_nb = count_neighbors(current_grid, BOLL_WEEVIL)

    is_empty = (current_grid == EMPTY)
    is_cotton = (current_grid == COTTON)
    is_weevil = (current_grid == BOLL_WEEVIL)

    # Rule 1: Cotton Regrowth (active only in Coexistence)
    if controls["P_GROW_NB"] > 0.0:
        p_grow = 1.0 - (1.0 - controls["P_GROW_NB"]) ** cotton_nb
        new_grid[is_empty & (np.random.rand(*shape) < p_grow)] = COTTON

    # Rules 2 & 3: Predation (-aCW) and Reproduction (+eaCW)
    p_attack = 1.0 - (1.0 - P_ATTACK_NB) ** weevil_nb
    attacked = is_cotton & (np.random.rand(*shape) < p_attack)
    reproduced = attacked & (np.random.rand(*shape) < P_REPRODUCE)
    new_grid[reproduced] = BOLL_WEEVIL
    new_grid[attacked & ~reproduced] = EMPTY

    # Optional Rule: Long-Range Flight / Buffer Jump (fixed P_JUMP_VAL when toggled ON)
    if use_jump:
        jump_nb = count_neighbors(current_grid, BOLL_WEEVIL, kernel=JUMP_KERNEL)
        jumped = is_cotton & ~attacked & (jump_nb > 0) & (np.random.rand(*shape) < P_JUMP_VAL)
        new_grid[jumped] = BOLL_WEEVIL

    # Rule 4: Unconditional Natural Mortality (-dW; flat 9% daily chance)
    new_grid[is_weevil & (np.random.rand(*shape) < P_STARVE)] = EMPTY

    # Rule 5: Local Walking Dispersal (D * nabla^2 W)
    return diffuse_weevils(new_grid, p_move=P_MOVE)

# --- Dark Theme Styling ---
BG_DARK = "#111215"
PANEL_DARK = "#1A1C22"
DISABLED_BG = "#14161B"
TRACK_DARK = "#262933"
ACCENT_BLUE = "#1E3A8A"
ACCENT_BLUE_HOVER = "#254BB5"
TEXT_PRIMARY = "#F3F4F6"
TEXT_MUTED = "#9CA3AF"
TEXT_DISABLED = "#4B5563"

CELL_COLORS = ["#22252E", "#22C55E", "#F59E0B", "#64748B"]
cmap = mcolors.ListedColormap(CELL_COLORS)
bounds = [-0.5, 0.5, 1.5, 2.5, 3.5]
norm = mcolors.BoundaryNorm(bounds, cmap.N)

# --- Initialize State & History ---
grid = build_grid(current_res, current_scenario, use_buffer)
history = [(0, grid.copy())]

# --- Figure & Layout ---
fig = plt.figure(figsize=(10.8, 9.8), facecolor=BG_DARK)

fig.text(0.03, 0.958, "Cotton vs. Boll Weevil CA", color=TEXT_PRIMARY,
         fontsize=14, fontweight="bold", va="center")
step_text = fig.text(0.31, 0.958, "Day: 0", color=TEXT_MUTED,
                     fontsize=11, va="center")

legend_handles = [
    mpatches.Patch(color=CELL_COLORS[0], label="Barren Soil"),
    mpatches.Patch(color=CELL_COLORS[1], label="Cotton"),
    mpatches.Patch(color=CELL_COLORS[2], label="Boll Weevil"),
    mpatches.Patch(color=CELL_COLORS[3], label="Buffer"),
]
fig.legend(handles=legend_handles, loc="upper center", ncol=4, frameon=False,
           bbox_to_anchor=(0.50, 0.922), labelcolor=TEXT_MUTED, fontsize=9.5)

ax_grid = fig.add_axes([0.12, 0.285, 0.76, 0.610], facecolor=BG_DARK)
image = ax_grid.imshow(grid, cmap=cmap, norm=norm, interpolation="nearest", zorder=1)

def configure_grid_view(current_grid):
    """Draws explicit per-cell outlines via LineCollection above the image."""
    global grid_lines
    rows, cols = current_grid.shape
    image.set_data(current_grid)
    image.set_extent((-0.5, cols - 0.5, rows - 0.5, -0.5))
    ax_grid.set_xlim(-0.5, cols - 0.5)
    ax_grid.set_ylim(rows - 0.5, -0.5)
    ax_grid.set_aspect("equal")
    ax_grid.set_xticks([])
    ax_grid.set_yticks([])

    if grid_lines is not None:
        grid_lines.remove()

    if rows <= 6:
        lw, alpha, line_color = 2.4, 0.95, "#111215"
    elif rows <= 15:
        lw, alpha, line_color = 1.3, 0.90, "#111215"
    else:
        lw, alpha, line_color = 0.35, 0.85, "#0B0C0F"

    v_lines = [[(x - 0.5, -0.5), (x - 0.5, rows - 0.5)] for x in range(cols + 1)]
    h_lines = [[(-0.5, y - 0.5), (cols - 0.5, y - 0.5)] for y in range(rows + 1)]
    grid_lines = LineCollection(
        v_lines + h_lines,
        colors=line_color,
        linewidths=lw,
        alpha=alpha,
        zorder=10,
    )
    ax_grid.add_collection(grid_lines)

    for spine in ax_grid.spines.values():
        spine.set_edgecolor("#4B5563")
        spine.set_linewidth(1.5)

configure_grid_view(grid)

# --- Counters ---
fig.text(0.30, 0.258, "COTTON", color=TEXT_MUTED, fontsize=9,
         fontweight="bold", ha="center")
cotton_count_txt = fig.text(0.30, 0.230, str(int(np.sum(grid == COTTON))),
                            color=TEXT_PRIMARY, fontsize=13, fontweight="bold", ha="center")

fig.text(0.50, 0.244, "|", color="#374151", fontsize=16, ha="center", va="center")

fig.text(0.70, 0.258, "BOLL WEEVILS", color=TEXT_MUTED, fontsize=9,
         fontweight="bold", ha="center")
weevil_count_txt = fig.text(0.70, 0.230, str(int(np.sum(grid == BOLL_WEEVIL))),
                            color=TEXT_PRIMARY, fontsize=13, fontweight="bold", ha="center")

# Dynamic Fixed-Probability Readout
rates_txt = fig.text(
    0.50, 0.194, "", color=TEXT_MUTED, fontsize=9.1, ha="center", va="center"
)

def update_rate_banner():
    jump_str = f"{P_JUMP_VAL:.3f}" if use_jump else "OFF"
    rates_txt.set_text(
        f"Fixed Probabilities  |  Attack/nb: {P_ATTACK_NB:.2f}  "
        f"Repro: {P_REPRODUCE:.2f}  Death: {P_STARVE:.2f}  Walk: {P_MOVE:.2f}  "
        f"|  Regrowth/nb: {controls['P_GROW_NB']:.3f}  |  Jump: {jump_str}"
    )

# --- Speed Slider ---
ax_s = fig.add_axes([0.19, 0.150, 0.70, 0.015], facecolor=TRACK_DARK)
for spine in ax_s.spines.values():
    spine.set_visible(False)
s_speed = Slider(ax_s, "Speed (days/s)  ", 0.5, 50.0, valinit=controls["SPEED"],
                 valstep=0.5, valfmt="%.1f", color="#E5E7EB")
s_speed.label.set_color(TEXT_MUTED)
s_speed.label.set_fontsize(9.5)
s_speed.valtext.set_color(TEXT_PRIMARY)
s_speed.valtext.set_fontsize(9.5)

def on_speed_change(_val):
    controls["SPEED"] = s_speed.val

s_speed.on_changed(on_speed_change)

# --- Top-Right Control Buttons ---
def style_button(ax_btn, label, bg=PANEL_DARK, fg=TEXT_PRIMARY, hover="#2A2E39", fontsize=9.2):
    for spine in ax_btn.spines.values():
        spine.set_edgecolor("#2E323D")
        spine.set_linewidth(1.0)
    btn = Button(ax_btn, label, color=bg, hovercolor=hover)
    btn.label.set_color(fg)
    btn.label.set_fontsize(fontsize)
    return btn

btn_buffer = style_button(fig.add_axes([0.425, 0.940, 0.105, 0.036]), "Buffer: ON", bg=ACCENT_BLUE, hover=ACCENT_BLUE_HOVER)
btn_jump   = style_button(fig.add_axes([0.538, 0.940, 0.102, 0.036]), "Jump: OFF")
btn_prev   = style_button(fig.add_axes([0.648, 0.940, 0.072, 0.036]), "Step -1")
btn_play   = style_button(fig.add_axes([0.728, 0.940, 0.075, 0.036]), "Pause")
btn_next   = style_button(fig.add_axes([0.811, 0.940, 0.072, 0.036]), "Step +1")
btn_reset  = style_button(fig.add_axes([0.891, 0.940, 0.079, 0.036]), "Reset")

# --- Bottom Segmented Bars: Scenario & Resolution ---
bar_left, bar_width = 0.19, 0.78

fig.text(0.03, 0.104, "Scenario", color=TEXT_MUTED, fontsize=10, va="center")
scenario_buttons = {}
scen_w = bar_width / len(SCENARIOS)
for idx, scen in enumerate(SCENARIOS):
    ax_sc = fig.add_axes([bar_left + idx * scen_w, 0.085, scen_w, 0.038])
    scenario_buttons[scen] = style_button(ax_sc, scen, fontsize=9.2)

fig.text(0.03, 0.048, "Resolution", color=TEXT_MUTED, fontsize=10, va="center")
res_buttons = {}
res_w = bar_width / len(RESOLUTIONS)
for idx, res in enumerate(RESOLUTIONS):
    ax_r = fig.add_axes([bar_left + idx * res_w, 0.029, res_w, 0.038])
    res_buttons[res] = style_button(ax_r, f"{res}x{res}", fontsize=9.5)

def is_scenario_allowed(scen, res):
    return res >= MIN_RES_FOR_SCENARIO[scen]

def set_toggle_style(btn, is_on):
    bg = ACCENT_BLUE if is_on else PANEL_DARK
    hover = ACCENT_BLUE_HOVER if is_on else "#2A2E39"
    btn.color = bg
    btn.hovercolor = hover
    btn.ax.set_facecolor(bg)

def refresh_button_styles():
    for scen, btn in scenario_buttons.items():
        allowed = is_scenario_allowed(scen, current_res)
        active = (scen == current_scenario) and allowed
        if not allowed:
            btn.color = DISABLED_BG
            btn.hovercolor = DISABLED_BG
            btn.ax.set_facecolor(DISABLED_BG)
            btn.label.set_color(TEXT_DISABLED)
            btn.label.set_fontweight("normal")
            btn.label.set_text(f"{scen} (100x100)")
        elif active:
            btn.color = ACCENT_BLUE
            btn.hovercolor = ACCENT_BLUE_HOVER
            btn.ax.set_facecolor(ACCENT_BLUE)
            btn.label.set_color(TEXT_PRIMARY)
            btn.label.set_fontweight("bold")
            btn.label.set_text(scen)
        else:
            btn.color = PANEL_DARK
            btn.hovercolor = "#262A34"
            btn.ax.set_facecolor(PANEL_DARK)
            btn.label.set_color(TEXT_MUTED)
            btn.label.set_fontweight("normal")
            btn.label.set_text(scen)

    for res, btn in res_buttons.items():
        active = (res == current_res)
        bg = ACCENT_BLUE if active else PANEL_DARK
        hover = ACCENT_BLUE_HOVER if active else "#262A34"
        fg = TEXT_PRIMARY if active else TEXT_MUTED
        btn.color = bg
        btn.hovercolor = hover
        btn.ax.set_facecolor(bg)
        btn.label.set_color(fg)
        btn.label.set_fontweight("bold" if active else "normal")

def apply_scenario_preset(scen):
    controls["P_GROW_NB"] = SCENARIO_GROW_NB[scen]
    update_rate_banner()

def update_counters():
    step_text.set_text(f"Day: {current_step}")
    cotton_count_txt.set_text(str(int(np.sum(grid == COTTON))))
    weevil_count_txt.set_text(str(int(np.sum(grid == BOLL_WEEVIL))))

def reset_clock():
    global last_tick, day_accumulator
    last_tick = time.perf_counter()
    day_accumulator = 0.0

def advance_one_day():
    """Runs one simulation step and records it in the undo history stack."""
    global grid, current_step
    grid = update_grid(grid)
    current_step += 1
    history.append((current_step, grid.copy()))
    if len(history) > MAX_HISTORY:
        history.pop(0)

def pause_sim():
    global is_paused
    is_paused = True
    btn_play.label.set_text("Play")
    reset_clock()

def step_forward_manual(_event):
    pause_sim()
    advance_one_day()
    image.set_data(grid)
    update_counters()
    fig.canvas.draw_idle()

def step_backward_manual(_event):
    global grid, current_step
    pause_sim()
    if len(history) > 1:
        history.pop()
        current_step, prev_grid = history[-1]
        grid = prev_grid.copy()
        image.set_data(grid)
        update_counters()
        fig.canvas.draw_idle()

def reset_simulation(_event=None):
    global grid, current_step, history
    grid = build_grid(current_res, current_scenario, use_buffer)
    current_step = 0
    history = [(0, grid.copy())]
    reset_clock()
    configure_grid_view(grid)
    update_counters()
    fig.canvas.draw_idle()

def set_scenario(scen):
    global current_scenario
    if not is_scenario_allowed(scen, current_res):
        return  # Locked at current resolution
    current_scenario = scen
    apply_scenario_preset(scen)
    refresh_button_styles()
    reset_simulation()

def set_resolution(res):
    global current_res, current_scenario
    current_res = res
    if not is_scenario_allowed(current_scenario, current_res):
        current_scenario = "Overconsumption"
        apply_scenario_preset(current_scenario)
    refresh_button_styles()
    s_speed.set_val(DEFAULT_SPEEDS[res])
    reset_simulation()

def toggle_play(_event):
    global is_paused
    is_paused = not is_paused
    btn_play.label.set_text("Play" if is_paused else "Pause")
    reset_clock()
    fig.canvas.draw_idle()

def toggle_buffer(_event):
    global use_buffer
    use_buffer = not use_buffer
    btn_buffer.label.set_text(f"Buffer: {'ON' if use_buffer else 'OFF'}")
    set_toggle_style(btn_buffer, use_buffer)
    reset_simulation()

def toggle_jump(_event):
    global use_jump
    use_jump = not use_jump
    btn_jump.label.set_text(f"Jump: {'ON' if use_jump else 'OFF'}")
    set_toggle_style(btn_jump, use_jump)
    update_rate_banner()
    fig.canvas.draw_idle()

btn_play.on_clicked(toggle_play)
btn_reset.on_clicked(reset_simulation)
btn_buffer.on_clicked(toggle_buffer)
btn_jump.on_clicked(toggle_jump)
btn_prev.on_clicked(step_backward_manual)
btn_next.on_clicked(step_forward_manual)

for sc in SCENARIOS:
    scenario_buttons[sc].on_clicked(lambda _ev, s=sc: set_scenario(s))
for r in RESOLUTIONS:
    res_buttons[r].on_clicked(lambda _ev, res=r: set_resolution(res))

apply_scenario_preset(current_scenario)
refresh_button_styles()

# --- Animation Loop (Fixed Fast Timer + Wall-Clock Accumulator) ---
def init_anim():
    reset_clock()
    return (image,)

def animate(_frame):
    global last_tick, day_accumulator
    now = time.perf_counter()

    if is_paused:
        last_tick = now
        return (image,)

    dt = min(now - last_tick, 0.25)
    last_tick = now
    day_accumulator += dt * controls["SPEED"]

    n_steps = int(day_accumulator)
    if n_steps > 0:
        day_accumulator -= n_steps
        for _ in range(min(n_steps, 25)):
            advance_one_day()
        image.set_data(grid)
        update_counters()

    return (image,)

animation = FuncAnimation(
    fig,
    animate,
    init_func=init_anim,
    interval=30,
    blit=False,
    cache_frame_data=False,
)

plt.show()