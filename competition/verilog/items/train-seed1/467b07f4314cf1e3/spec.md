Write a synthesizable Verilog module named `engine_0d0d0f`.

Ports:
- input        clk
- input         rst
- input         sensor
- output [2:0]  sig

Behaviour: a traffic-light controller, sequential on the rising edge of `clk`. The light cycles green, yellow, red, green, ... Each phase is shown for a fixed number of clock cycles (observations after successive rising edges): green 4, yellow 2, red 5. `sig` is one-hot: `sig` = 3'b001 for green, 3'b010 for yellow, 3'b100 for red. If `sensor` is 1 at the rising edge that would end green (green has already shown for its 4 cycles), green is held for one more cycle instead; it ends at the first such edge where `sensor` is 0. `sensor` is ignored at every other edge. `rst` is a synchronous reset, active high: on a rising edge where it is active the controller restarts at the first cycle of green.

Example: just after reset, `sensor` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `sig` = 3'b001, 3'b001, 3'b001, 3'b010, 3'b010, 3'b100, 3'b100, 3'b100, 3'b100, 3'b100, 3'b001, 3'b001 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
