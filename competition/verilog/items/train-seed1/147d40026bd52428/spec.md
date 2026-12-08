Write a synthesizable Verilog module named `unit_aec59b`.

Ports:
- input        clk
- input         rst
- input  [1:0]  c
- output        v
- output [2:0]  q

Sequential circuit (rising edge of `clk`, synchronous controls). The machine sells one item for 5 units. Each rising edge adds the value of `c` to the credit (code 0: nothing, 1: 1, 2: 2, 3: 3). When the credit after an edge is at least 5, `v` reads 1 until the next edge and the excess (credit minus 5) stays as credit for the next purchase. `q` always shows the credit held after the latest edge. `rst` is a synchronous reset, active high: on a rising edge where it is active the credit becomes 0 and both outputs become 0, whatever `c` is.

Example: just after reset, `c` = 2'd1, 2'd2, 2'd3, 2'd0, 2'd3, 2'd3, 2'd1, 2'd0 at successive rising edges gives (`v`, `q`) = (0, 1), (0, 3), (1, 1), (0, 1), (0, 4), (1, 2), (0, 3), (0, 3) after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
