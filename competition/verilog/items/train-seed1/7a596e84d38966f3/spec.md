Write a synthesizable Verilog module named `core_d29b5f`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  c
- output        v
- output [3:0]  q

Behaviour: a vending controller, sequential on the rising edge of `clk`. `c` reports the coin inserted at each rising edge: 2'd0 none, 2'd1 a coin worth 1, 2'd2 a coin worth 2, 2'd3 a coin worth 5. At each edge the coin's value is added to the credit held. If the credit then reaches the price of 5 or more, an item is sold: `v` is 1 for the cycle after that edge (0 otherwise) and the excess (credit minus 5) stays as credit for the next purchase. `q` always shows the credit held after the latest edge. `rst_n` is a synchronous reset, active low: on a rising edge where it is active the credit becomes 0 and both outputs become 0, whatever `c` is.

Example: just after reset, `c` = 2'd1, 2'd2, 2'd3, 2'd0, 2'd3, 2'd3, 2'd1, 2'd0 at successive rising edges gives (`v`, `q`) = (0, 1), (0, 3), (1, 3), (0, 3), (1, 3), (1, 3), (0, 4), (0, 4) after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
