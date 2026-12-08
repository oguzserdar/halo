Write a synthesizable Verilog module named `cell_08da5b`.

Ports:
- input        clk
- input         rst_n
- input         sensor
- output [1:0]  sig

Behaviour: a traffic-light controller, sequential on the rising edge of `clk`. The light cycles green, yellow, red, green, ... Each phase is shown for a fixed number of clock cycles (observations after successive rising edges): green 5, yellow 2, red 4. `sig` is a 2-bit code: 2'b01 green, 2'b10 yellow, 2'b00 red. If `sensor` is 1 at the rising edge that would end green (green has already shown for its 5 cycles), green is held for one more cycle instead; it ends at the first such edge where `sensor` is 0. `sensor` is ignored at every other edge. `rst_n` is a synchronous reset, active low: on a rising edge where it is active the controller restarts at the first cycle of green.

Example: just after reset, `sensor` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `sig` = 2'b01, 2'b01, 2'b01, 2'b01, 2'b10, 2'b10, 2'b00, 2'b00, 2'b00, 2'b00, 2'b01, 2'b01 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
