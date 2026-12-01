# Cotton vs. Boll Weevil Cellular Automaton

### Overview

This project models the predator-prey interaction between cotton and the mobile boll weevil by translating a continuous, non-delay Lotka-Volterra system into a discrete Cellular Automaton (CA). Cellular automation is a grid-based modeling technique where each cell represents a finite state (e.g., cotton, weevil, empty) and evolves over discrete time steps according to local rules and their neighboring cell.

### Continuous Mathematical Foundation

For normalized cotton density $c(t) = C/K$ and boll weevil density $w(t) = W/K$:

$$
\frac{dc}{dt} = r\,c\,(1 - c - w) - a\,c\,w
$$

$$
\frac{dw}{dt} = e\,a\,c\,w - d\,w
$$

* **$r$ (Crop Regrowth Rate):** Set to $0$ in single-season scenarios (`Overconsumption`, `Extinction`), where barren soil cannot spontaneously regrow cotton, and set to $r = 0.80$ in multi-season `Coexistence`.
* **$a$ (Predation Rate):** Rate at which boll weevils locate and destroy cotton fruiting structures.
* **$e$ (Conversion Efficiency):** Fraction of destroyed cotton sites that produce a surviving adult weevil.
* **$d$ (Natural Mortality Rate):** Unconditional daily death rate applied to every boll weevil.

### Translating to a 2D Cellular Automaton 

Each grid cell holds one of four states evaluated at **1 time step = 1 day**:

* `EMPTY = 0` — Barren or senesced soil.
* `COTTON = 1` — Stationary cotton crop.
* `BOLL_WEEVIL = 2` — Active boll weevil pest.
* `BUFFER = 3` — Impermeable non-host / fallow / pesticide border or barrier strip.


1. **Cotton Regrowth (`P_GROW_SINGLE`):** Active only in **Coexistence** (`9.5%` per adjacent cotton cell; `0%` in all single-season scenarios). Barren soil with $n_C = 0$ stays barren.
2. **Predation (`P_ATTACK_SINGLE = 33%`, Fixed) & Reproduction (`P_REPRODUCE = 35%`, Fixed):** Each adjacent weevil has an independent 33% daily chance of destroying a cotton cell (33% for 1 weevil, 70% along a 3-weevil front, 96% when surrounded). A destroyed cotton cell becomes a new `BOLL_WEEVIL` with 35% probability; otherwise it becomes `EMPTY`.
3. **Optional Buffer Jump** (`P_JUMP_VAL` = 0.005): When `ON`, any unattacked cotton cell with a weevil 2–6 cells away converts to `BOLL_WEEVIL` with 0.5% daily chance.
4. **Optional Cotton Decay (`P_DECAY`):** Untouched cotton transitions to `EMPTY` with daily probability `P_DECAY` (default `0.000`).
5. **Unconditional Natural Mortality (`P_STARVE = 9%`, Fixed):** Strictly memoryless (no delay timer). Every weevil has a flat 9% daily death probability, giving an average lifespan of $1 / 0.09 \approx 11.1$ days.
6. **Local Walking Dispersal (`P_MOVE = 50%`, Fixed):** Surviving weevils attempt one random step into an adjacent `EMPTY` cell; occupied cells and `BUFFER` cells block movement.


### Initial Parameter Calibration

| Parameter | Fixed Value | Empirical Basis & Source |
| :--- | :---: | :--- |
| **`P_ATTACK_SINGLE`** | `0.33` / neighbor | Yields 33% (1 weevil), 70% (3-weevil front), and 96% (8 weevils), matching daily square-puncturing rates in warm Texas summer cotton (Hunter & Hinds, 1905; Greenberg et al., 2005). |
| **`P_REPRODUCE`** | `0.35` | Field life-table studies show 20–50% egg-to-adult survival in shed squares due to heat desiccation and predation (Curry et al., 1980; Sturm & Sterling, 1990). |
| **`P_STARVE`** | `0.09` / day | Flat daily mortality yields an average lifespan of $\approx 11.1$ days, matching active non-diapausing adult survival in hot summer field conditions (Hunter & Hinds, 1905; Showler, 2008). |
| **`P_MOVE`** | `0.50` / day | Reflects local walking dispersal (~80% of newly emerged adult dispersal occurs on foot). |

### Scenario Presets & Resolution Limits

| Scenario | Min Resolution | Regrowth / Neighbor | `2x2` Core Matrix | Larger Grids (`10x10`–`100x100`) |
| :--- | :---: | :---: | :---: | :--- |
| **All Barren** | `2x2` | `0.0%` | All `EMPTY` | All `EMPTY`; stays $(0, 0)$. |
| **Overconsumption** | `2x2` | `0.0%` | `[[C, W], [E, C]]` | 100% `COTTON` + small `WEEVIL` outbreak cluster. |
| **Coexistence** | `100x100` | `9.5%` | *Locked (100+)* | 55% `COTTON`, 10% `WEEVIL`, 35% `EMPTY`. |
| **Extinction** | `2x2` | `0.0%` | `[[C, W], [W, E]]` | 25% `COTTON`, 65% `WEEVIL`, 10% `EMPTY`; collapses to $(0, 0)$. |
| **Cotton Dominance** | `2x2` | `0.0%` | `[[C, C], [C, E]]` | 100% `COTTON`, 0 weevils; persists unless `Cotton Decay` is raised. |

### References

* Curry, G. L., Sharpe, P. J. H., DeMichele, D. W., & Cate, J. R. (1980). Towards a management model of the cotton-boll weevil ecosystem. *Journal of Environmental Management*, 11, 187–223.
* Greenberg, S. M., Setamou, M., Sappington, T. W., Liu, T.-X., Coleman, R. J., & Armstrong, J. S. (2005). Temperature-dependent development and reproduction of the boll weevil (*Coleoptera: Curculionidae*). *Environmental Entomology*, 34(4), 767–773.
* Hunter, W. D., & Hinds, W. E. (1905). *The Mexican Cotton Boll Weevil*. USDA Bureau of Entomology Bulletin No. 51.
* Showler, A. T. (2008). Longevity and egg development of adult female boll weevils fed exclusively on different parts and stages of cotton fruiting bodies. *Journal of Economic Entomology*, 101(4), 1207–1213.
* Sturm, M. M., & Sterling, W. L. (1990). Geographical patterns of boll weevil mortality: Observations and hypothesis. *Environmental Entomology*, 19(1), 59–65.