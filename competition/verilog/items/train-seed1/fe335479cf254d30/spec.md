Write a synthesizable Verilog module named `unit_1527f2`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  cin
- output        dispense
- output [3:0]  bal

Sequential circuit (rising edge of `clk`, synchronous controls). The machine sells one item for 6 units. Each rising edge adds the value of `cin` to the credit (code 0: nothing, 1: 1, 2: 2, 3: 3). When the credit after an edge is at least 6, `dispense` reads 1 until the next edge and the excess (credit minus 6) stays as credit for the next purchase. `bal` always shows the credit held after the latest edge. `rst_n` is a synchronous reset, active low: on a rising edge where it is active the credit becomes 0 and both outputs become 0, whatever `cin` is.

Example: just after reset, `cin` = 2'd1, 2'd2, 2'd3, 2'd0, 2'd3, 2'd3, 2'd1, 2'd0 at successive rising edges gives (`dispense`, `bal`) = (0, 1), (0, 3), (1, 0), (0, 0), (0, 3), (1, 0), (0, 1), (0, 1) after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
