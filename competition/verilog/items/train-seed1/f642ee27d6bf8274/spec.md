Write a synthesizable Verilog module named `cell_9f7ec6`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  money
- output        sell
- output [3:0]  held

Sequential circuit (rising edge of `clk`, synchronous controls). The machine sells one item for 7 units. Each rising edge adds the value of `money` to the credit (code 0: nothing, 1: 1, 2: 2, 3: 5). When the credit after an edge is at least 7, `sell` reads 1 until the next edge and the excess (credit minus 7) stays as credit for the next purchase. `held` always shows the credit held after the latest edge. `rst_n` is a synchronous reset, active low: on a rising edge where it is active the credit becomes 0 and both outputs become 0, whatever `money` is.

Example: just after reset, `money` = 2'd1, 2'd2, 2'd3, 2'd0, 2'd3, 2'd3, 2'd1, 2'd0 at successive rising edges gives (`sell`, `held`) = (0, 1), (0, 3), (1, 1), (0, 1), (0, 6), (1, 4), (0, 5), (0, 5) after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
