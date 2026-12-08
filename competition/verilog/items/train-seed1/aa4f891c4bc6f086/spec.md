Write a synthesizable Verilog module named `engine_55b686`.

Ports:
- input        clk
- input         rst
- input  [1:0]  money
- output        sell
- output [1:0]  back

Behaviour: a vending controller, sequential on the rising edge of `clk`. `money` reports the coin inserted at each rising edge: 2'd0 none, 2'd1 a coin worth 1, 2'd2 a coin worth 2, 2'd3 a coin worth 3. At each edge the coin's value is added to the credit held. If the credit then reaches the price of 4 or more, an item is sold: `sell` is 1 for the cycle after that edge (0 otherwise) and the credit goes back to 0 while `back` shows the excess (credit minus 4) for that same cycle; `back` is 0 in every cycle without a sale. `rst` is a synchronous reset, active high: on a rising edge where it is active the credit becomes 0 and both outputs become 0, whatever `money` is.

Example: just after reset, `money` = 2'd1, 2'd2, 2'd3, 2'd0, 2'd3, 2'd3, 2'd1, 2'd0 at successive rising edges gives (`sell`, `back`) = (0, 0), (0, 0), (1, 2), (0, 0), (0, 0), (1, 2), (0, 0), (0, 0) after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
