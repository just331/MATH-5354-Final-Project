# Cotton vs. Boll Weevil Cellular Automaton

## Overview

This project models the predator-prey interaction between cotton and the mobile boll weevil by translating a continuous, non-delay Lotka-Volterra system into a discrete Cellular Automaton (CA).

## Continuous Mathematical Foundation

On normalized spatial densities $c = C/K$ (cotton) and $w = W/K$ (boll weevils), the continuous non-delay system is:

$$
\frac{dc}{dt} = r c (1 - c - w) - a c w - \mu_C c
$$

$$
\frac{dw}{dt} = e a c w - d w + D \nabla^2 w
$$

* **Logistic Crop Regrowth ($r c (1 - c - w)$):** Set to $r = 0$ for single-season scenarios (barren soil never self-seeds) and active only in **Coexistence** to model continuous fruiting/multi-season replenishment.
*** **Mass-Action Predation ($-a c w$) & Reproduction ($+e a c w$):** Cotton loss and weevil emergence proportional to local encount**ers.
* **Optional Crop Senescence ($-\mu_C c$):** Models the finite fruiting window of unharvested cotton when enabled.
* **Unconditional Mortality ($-d w$):** Constant daily death rate for active weevils.
* **Local Dispersal ($+D \nabla^2 w$):** Walking movement of adult boll weevils across open soil.

## Discrete CA States & Logic

Each grid cell holds one of four states evaluated at **1 time step = 1 day**:

* `EMPTY = 0` — Barren or senesced soil.
* `COTTON = 1` — Stationary cotton crop.
* `BOLL_WEEVIL = 2` — Active boll weevil pest.
* `BUFFER = 3` — Impermeable non-host / fallow / pesticide border or barrier strip.


1. **Cotton Regrowth (`P_GROW_SINGLE`):** Active only in **Coexistence** (`9.5%` per adjacent cotton cell; `0%` in all single-season scenarios). Barren soil with $n_C = 0$ stays barren.
2. **Predation (`P_ATTACK_SINGLE = 33%`, Fixed) & Reproduction (`P_REPRODUCE = 35%`, Fixed):** Each adjacent weevil has an independent 33% daily chance of destroying a cotton cell (33% for 1 weevil, 70% along a 3-weevil front, 96% when surrounded). A destroyed cotton cell becomes a new `BOLL_WEEVIL` with 35% probability; otherwise it becomes `EMPTY`.
3. Optional Buffer Jump (Jump: OFF / ON, P_JUMP_VAL = 0.005): When toggled ON, every unattacked COTTON cell checks a flight ring spanning radii 2 to 6 cells (JUMP_RADIUS = 6, skipping immediate walking neighbors). If at least one BOLL_WEEVIL sits inside that ring, the cotton cell is colonized as BOLL_WEEVIL with a daily probability of 0.005 (0.5%). Because this roll runs independently on every exposed cotton cell along the barrier, even 0.5% per cell reliably produces winged breaches across the 5-cell central buffer on 100x100. When OFF, buffers are completely impermeable.
4. **Optional Cotton Decay (`P_DECAY`):** Untouched cotton transitions to `EMPTY` with daily probability `P_DECAY` (default `0.000`).
5. **Unconditional Natural Mortality (`P_STARVE = 9%`, Fixed):** Strictly memoryless (no delay timer). Every weevil has a flat 9% daily death probability, giving an average lifespan of $1 / 0.09 \approx 11.1$ days.
6. **Local Walking Dispersal (`P_MOVE = 50%`, Fixed):** Surviving weevils attempt one random step into an adjacent `EMPTY` cell; occupied cells and `BUFFER` cells block movement.


## Initial Parameter Calibration

| Parameter | Fixed Value | Empirical Basis & Source |
| :--- | :---: | :--- |
| **`P_ATTACK_SINGLE`** | `0.33` / neighbor | Yields 33% (1 weevil), 70% (3-weevil front), and 96% (8 weevils), matching daily square-puncturing rates in warm Texas summer cotton (Hunter & Hinds, 1905; Greenberg et al., 2005). |
| **`P_REPRODUCE`** | `0.35` | Field life-table studies show 20–50% egg-to-adult survival in shed squares due to heat desiccation and predation (Curry et al., 1980; Sturm & Sterling, 1990). |
| **`P_STARVE`** | `0.09` / day | Flat daily mortality yields an average lifespan of $\approx 11.1$ days, matching active non-diapausing adult survival in hot summer field conditions (Hunter & Hinds, 1905; Showler, 2008). |
| **`P_MOVE`** | `0.50` / day | Reflects local walking dispersal (~80% of newly emerged adult dispersal occurs on foot). |

## Scenario Presets & Resolution Limits

| Scenario | Min Resolution | Regrowth / Neighbor | `2x2` Core Matrix | Larger Grids (`10x10`–`100x100`) |
| :--- | :---: | :---: | :---: | :--- |
| **All Barren** | `2x2` | `0.0%` | All `EMPTY` | All `EMPTY`; stays $(0, 0)$. |
| **Overconsumption** | `2x2` | `0.0%` | `[[C, W], [E, C]]` | 100% `COTTON` + small `WEEVIL` outbreak cluster. |
| **Coexistence** | `100x100` | `9.5%` | *Locked (100+)* | 55% `COTTON`, 10% `WEEVIL`, 35% `EMPTY`. |
| **Extinction** | `2x2` | `0.0%` | `[[C, W], [W, E]]` | 25% `COTTON`, 65% `WEEVIL`, 10% `EMPTY`; collapses to $(0, 0)$. |
| **Cotton Dominance** | `2x2` | `0.0%` | `[[C, C], [C, E]]` | 100% `COTTON`, 0 weevils; persists unless `Cotton Decay` is raised. |

## References

* Curry, G. L., Sharpe, P. J. H., DeMichele, D. W., & Cate, J. R. (1980). Towards a management model of the cotton-boll weevil ecosystem. *Journal of Environmental Management*, 11, 187–223.
* Greenberg, S. M., Setamou, M., Sappington, T. W., Liu, T.-X., Coleman, R. J., & Armstrong, J. S. (2005). Temperature-dependent development and reproduction of the boll weevil (*Coleoptera: Curculionidae*). *Environmental Entomology*, 34(4), 767–773.
* Hunter, W. D., & Hinds, W. E. (1905). *The Mexican Cotton Boll Weevil*. USDA Bureau of Entomology Bulletin No. 51.
* Showler, A. T. (2008). Longevity and egg development of adult female boll weevils fed exclusively on different parts and stages of cotton fruiting bodies. *Journal of Economic Entomology*, 101(4), 1207–1213.
* Sturm, M. M., & Sterling, W. L. (1990). Geographical patterns of boll weevil mortality: Observations and hypothesis. *Environmental Entomology*, 19(1), 59–65.