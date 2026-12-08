Write a synthesizable Verilog module named `stage_b60893`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  cin
- output        dispense
- output [2:0]  ret

Sequential circuit (rising edge of `clk`, synchronous controls). The machine sells one item for 3 units. Each rising edge adds the value of `cin` to the credit (code 0: nothing, 1: 1, 2: 2, 3: 5). When the credit after an edge is at least 3, `dispense` reads 1 until the next edge and the credit goes back to 0 while `ret` shows the excess (credit minus 3) for that same cycle; `ret` is 0 in every cycle without a sale. `rst_n` is a synchronous reset, active low: on a rising edge where it is active the credit becomes 0 and both outputs become 0, whatever `cin` is.

Example: just after reset, `cin` = 2'd1, 2'd2, 2'd3, 2'd0, 2'd3, 2'd3, 2'd1, 2'd0 at successive rising edges gives (`dispense`, `ret`) = (0, 0), (1, 0), (1, 2), (0, 0), (1, 2), (1, 2), (0, 0), (0, 0) after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
