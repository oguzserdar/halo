Write a synthesizable Verilog module named `path_f060a2`.

Ports:
- input        clk
- input         rst_n
- input         ped
- output [2:0]  lamp

Behaviour: a traffic-light controller, sequential on the rising edge of `clk`. The light cycles green, yellow, red, green, ... Each phase is shown for a fixed number of clock cycles (observations after successive rising edges): green 4, yellow 1, red 5. `lamp` is one-hot: `lamp` = 3'b001 for green, 3'b010 for yellow, 3'b100 for red. If `ped` is 1 at the rising edge that would end green (green has already shown for its 4 cycles), green is held for one more cycle instead; it ends at the first such edge where `ped` is 0. `ped` is ignored at every other edge. `rst_n` is a synchronous reset, active low: on a rising edge where it is active the controller restarts at the first cycle of green.

Example: just after reset, `ped` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `lamp` = 3'b001, 3'b001, 3'b001, 3'b010, 3'b100, 3'b100, 3'b100, 3'b100, 3'b100, 3'b001, 3'b001, 3'b001 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
