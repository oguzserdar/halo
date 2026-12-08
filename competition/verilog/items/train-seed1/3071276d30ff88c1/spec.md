Write a synthesizable Verilog module named `engine_3f20e1`.

Ports:
- input        clk
- input         rst
- input         req
- output [2:0]  light

Behaviour: a traffic-light controller, sequential on the rising edge of `clk`. The light cycles green, yellow, red, green, ... Each phase is shown for a fixed number of clock cycles (observations after successive rising edges): green 2, yellow 2, red 4. `light` is one-hot: `light` = 3'b001 for green, 3'b010 for yellow, 3'b100 for red. If `req` is 1 at a rising edge while the light is green, green ends at that edge: the light is yellow after it (its yellow phase starts there), however long green has lasted. `req` is ignored in yellow and red. `rst` is a synchronous reset, active high: on a rising edge where it is active the controller restarts at the first cycle of green.

Example: just after reset, `req` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `light` = 3'b001, 3'b010, 3'b010, 3'b100, 3'b100, 3'b100, 3'b100, 3'b001, 3'b001, 3'b010, 3'b010, 3'b100 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
