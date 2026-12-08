Write a synthesizable Verilog module named `stage_e8cea7`.

Ports:
- input        clk
- input         rst
- input  [1:0]  money
- output        sell
- output [1:0]  back

Sequential circuit (rising edge of `clk`, synchronous controls). The machine sells one item for 3 units. Each rising edge adds the value of `money` to the credit (code 0: nothing, 1: 1, 2: 2, 3: 3). When the credit after an edge is at least 3, `sell` reads 1 until the next edge and the credit goes back to 0 while `back` shows the excess (credit minus 3) for that same cycle; `back` is 0 in every cycle without a sale. `rst` is a synchronous reset, active high: on a rising edge where it is active the credit becomes 0 and both outputs become 0, whatever `money` is.

Example: just after reset, `money` = 2'd1, 2'd2, 2'd3, 2'd0, 2'd3, 2'd3, 2'd1, 2'd0 at successive rising edges gives (`sell`, `back`) = (0, 0), (1, 0), (1, 0), (0, 0), (1, 0), (1, 0), (0, 0), (0, 0) after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
