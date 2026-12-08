Write a synthesizable Verilog module named `cell_104e61`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  money
- output        sell
- output [3:0]  held

Behaviour: a vending controller, sequential on the rising edge of `clk`. `money` reports the coin inserted at each rising edge: 2'd0 none, 2'd1 a coin worth 1, 2'd2 a coin worth 2, 2'd3 a coin worth 5. At each edge the coin's value is added to the credit held. If the credit then reaches the price of 6 or more, an item is sold: `sell` is 1 for the cycle after that edge (0 otherwise) and the excess (credit minus 6) stays as credit for the next purchase. `held` always shows the credit held after the latest edge. `rst_n` is a synchronous reset, active low: on a rising edge where it is active the credit becomes 0 and both outputs become 0, whatever `money` is.

Example: just after reset, `money` = 2'd1, 2'd2, 2'd3, 2'd0, 2'd3, 2'd3, 2'd1, 2'd0 at successive rising edges gives (`sell`, `held`) = (0, 1), (0, 3), (1, 2), (0, 2), (1, 1), (1, 0), (0, 1), (0, 1) after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
