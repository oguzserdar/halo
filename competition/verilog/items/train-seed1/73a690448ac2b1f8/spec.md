Write a synthesizable Verilog module named `cell_c5bd0d`.

Ports:
- input        clk
- input         rst
- input  [1:0]  cin
- output        dispense
- output [3:0]  bal

Behaviour: a vending controller, sequential on the rising edge of `clk`. `cin` reports the coin inserted at each rising edge: 2'd0 none, 2'd1 a coin worth 1, 2'd2 a coin worth 2, 2'd3 a coin worth 3. At each edge the coin's value is added to the credit held. If the credit then reaches the price of 6 or more, an item is sold: `dispense` is 1 for the cycle after that edge (0 otherwise) and the excess (credit minus 6) stays as credit for the next purchase. `bal` always shows the credit held after the latest edge. `rst` is a synchronous reset, active high: on a rising edge where it is active the credit becomes 0 and both outputs become 0, whatever `cin` is.

Example: just after reset, `cin` = 2'd1, 2'd2, 2'd3, 2'd0, 2'd3, 2'd3, 2'd1, 2'd0 at successive rising edges gives (`dispense`, `bal`) = (0, 1), (0, 3), (1, 0), (0, 0), (0, 3), (1, 0), (0, 1), (0, 1) after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
