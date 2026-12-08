Write a synthesizable Verilog module named `core_331301`.

Ports:
- input        clk
- input         rst_n
- input         ped
- output [1:0]  lamp

Behaviour: a traffic-light controller, sequential on the rising edge of `clk`. The light cycles green, yellow, red, green, ... Each phase is shown for a fixed number of clock cycles (observations after successive rising edges): green 4, yellow 1, red 4. `lamp` is a 2-bit code: 2'b01 green, 2'b10 yellow, 2'b00 red. If `ped` is 1 at a rising edge while the light is green, green ends at that edge: the light is yellow after it (its yellow phase starts there), however long green has lasted. `ped` is ignored in yellow and red. `rst_n` is a synchronous reset, active low: on a rising edge where it is active the controller restarts at the first cycle of red.

Example: just after reset, `ped` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `lamp` = 2'b00, 2'b00, 2'b00, 2'b01, 2'b01, 2'b01, 2'b10, 2'b00, 2'b00, 2'b00, 2'b00, 2'b01 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
