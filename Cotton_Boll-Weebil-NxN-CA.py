import numpy as np
import matplotlib
matplotlib.use("TkAgg")  # Must come before importing pyplot
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from matplotlib.animation import FuncAnimation
from scipy.signal import convolve2d

# Define the CA parameters
P_GROW = 0.4
P_ATTACK = 0.6
P_REPRODUCE = 0.6
P_STARVE = 0.3

# State definitions
EMPTY = 0
COTTON = 1
BOLL_WEEVIL = 2

def count_neighbors(grid, state):
    """Count the number of neighbors in a given state for each cell in the grid."""
    kernel = np.array([[1, 1, 1],
                       [1, 0, 1],
                       [1, 1, 1]])
    # create a grid where edges wrap around (toroidal)
    binary_grid = (grid == state).astype(int)
    return convolve2d(binary_grid, kernel, mode='same', boundary='wrap')

def update_grid(grid):
    """Update the grid based on the CA rules."""
    new_grid = grid.copy()

    # Count neighbors for each state
    cotton_neighbors = count_neighbors(grid, COTTON)
    boll_weevil_neighbors = count_neighbors(grid, BOLL_WEEVIL)

    # Iterate through each cell in the grid
    for i in range(grid.shape[0]):
        for j in range(grid.shape[1]):
            cell = grid[i, j]

            # Rule 1: Cotton Growth
            if cell == EMPTY:
                if cotton_neighbors[i, j] > 0 and np.random.rand() < P_GROW:
                    new_grid[i, j] = COTTON

            # Rule 2 & 3: Predation and Reproduction
            elif cell == COTTON:
                if boll_weevil_neighbors[i, j] > 0 and np.random.rand() < P_ATTACK:
                    if np.random.rand() < P_REPRODUCE:
                        new_grid[i, j] = BOLL_WEEVIL
                    else:
                        new_grid[i, j] = EMPTY

            # Rule 4: Weevil Starvation
            elif cell == BOLL_WEEVIL:
                if cotton_neighbors[i, j] == 0 and np.random.rand() < P_STARVE:
                    new_grid[i, j] = EMPTY

    return new_grid

# --- 2x2 Phase 1 Initialization ---

# Initial empty 2x2 grid
# dirt should be baron not produce cotton
grid = np.array([[EMPTY, EMPTY],
                 [EMPTY, EMPTY]])

# 2x2 grid example for overconsumption scenario
overconsumption_grid = np.array([[COTTON, BOLL_WEEVIL],[EMPTY, COTTON]])

# 2x2 grid example for coexistence scenario
coexistence_grid = np.array([[COTTON, BOLL_WEEVIL],[COTTON, EMPTY]])

# 2x2 grid example for an extinction scenario
extinction_grid = np.array([[COTTON, BOLL_WEEVIL],[BOLL_WEEVIL, EMPTY]])

# 2x2 grid example for cotton dominance scenario
cotton_dominance_grid = np.array([[COTTON, COTTON],[COTTON, EMPTY]])

# --- Visualization Setup ---
# Hex colors: Dirt (Brown), Cotton (Green), Weevil (Black)
cmap = mcolors.ListedColormap(['#8B4513', '#228B22', '#000000'])
bounds = [-0.5, 0.5, 1.5, 2.5]
norm = mcolors.BoundaryNorm(bounds, cmap.N)

initial_grid = cotton_dominance_grid.copy()
grid = initial_grid.copy()

fig, ax = plt.subplots(figsize=(4, 4))
image = ax.imshow(grid, cmap=cmap, norm=norm)
title = ax.set_title("Time Step: 0")

# Grid formatting for 2x2 clarity
ax.set_xticks(np.arange(-.5, 2, 1), minor=True)
ax.set_yticks(np.arange(-.5, 2, 1), minor=True)
ax.grid(which='minor', color='white', linestyle='-', linewidth=3)
ax.tick_params(which='both', bottom=False, left=False, labelbottom=False, labelleft=False)

def animate(step):
    global grid

    if step == 0:
        grid = initial_grid.copy()
    else:
        grid = update_grid(grid)

    image.set_data(grid)
    title.set_text(f"Time Step: {step}")
    return image, title

animation = FuncAnimation(
    fig,
    animate,
    frames=range(10),
    interval=2000,
    repeat=True,
)

plt.show()