# MATH-5354-Final-Project
MATH-5354-Final-Project

1. Cotton Growth (P_GROW)
   1. Continuous Equivalent: rC(1-C/K)
   2. CA Logic: Replaces intrinsic growth rate (r) and carrying capacity (K). An EMPTY cell only grows COTTON if adjacent cell provides the cotton seed and it cannot exceed grid boundary (K)
2. Predation ( P_ATTACK)
   1. Continuous Equiv: -aCB_W
   2. CA Logic: Replaces attach rate (a). A COTTON cell is removed if it encounters an adjacent BOLL_WEEVIL
3. Pest Reproduction (P_REPRODUCTION)
   1. Continuous Equiv: ebCB_W
   2. CA Logic: Replaces consumption rate (b) and conversion efficiency (e). A destroyed COTTON cell only transitions into BOLL_WEEVIL cell if check passes
4. Pest Mortality (P_STARVE)
   1. Continuous Equiv: -dB_W
   2. CA Logic: Replaces constant death rate (d). If a BOLL_WEVIL has no adjacent COTTON cells to consume, it will likely starve out
   3. *less strict* 