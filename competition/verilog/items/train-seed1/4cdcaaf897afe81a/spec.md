Write a synthesizable Verilog module named `cell_534a7e`.

Ports:
- input        clk
- input         rst_n
- input         req
- output [2:0]  light

Behaviour: a traffic-light controller, sequential on the rising edge of `clk`. The light cycles green, yellow, red, green, ... Each phase is shown for a fixed number of clock cycles (observations after successive rising edges): green 5, yellow 3, red 4. `light` is one-hot: `light` = 3'b001 for green, 3'b010 for yellow, 3'b100 for red. If `req` is 1 at the rising edge that would end green (green has already shown for its 5 cycles), green is held for one more cycle instead; it ends at the first such edge where `req` is 0. `req` is ignored at every other edge. `rst_n` is a synchronous reset, active low: on a rising edge where it is active the controller restarts at the first cycle of green.

Example: just after reset, `req` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `light` = 3'b001, 3'b001, 3'b001, 3'b001, 3'b010, 3'b010, 3'b010, 3'b100, 3'b100, 3'b100, 3'b100, 3'b001 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
