Write a synthesizable Verilog module named `cell_a7bd98`.

Ports:
- input        clk
- input         rst
- input         ped
- output [1:0]  lamp

Behaviour: a traffic-light controller, sequential on the rising edge of `clk`. The light cycles green, yellow, red, green, ... Each phase is shown for a fixed number of clock cycles (observations after successive rising edges): green 5, yellow 2, red 3. `lamp` is a 2-bit code: 2'b01 green, 2'b10 yellow, 2'b00 red. If `ped` is 1 at the rising edge that would end green (green has already shown for its 5 cycles), green is held for one more cycle instead; it ends at the first such edge where `ped` is 0. `ped` is ignored at every other edge. `rst` is a synchronous reset, active high: on a rising edge where it is active the controller restarts at the first cycle of green.

Example: just after reset, `ped` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `lamp` = 2'b01, 2'b01, 2'b01, 2'b01, 2'b10, 2'b10, 2'b00, 2'b00, 2'b00, 2'b01, 2'b01, 2'b01 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
