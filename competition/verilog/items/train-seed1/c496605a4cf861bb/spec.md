Write a synthesizable Verilog module named `stage_0fcef1`.

Ports:
- input        clk
- input         rst_n
- input         sensor
- output [1:0]  sig

Sequential circuit (rising edge of `clk`, synchronous controls). It drives one road's light through the phases green (2 cycles), yellow (3 cycles) and red (4 cycles), then back to green. `sig` is a 2-bit code: 2'b01 green, 2'b10 yellow, 2'b00 red. If `sensor` is 1 at the rising edge that would end green (green has already shown for its 2 cycles), green is held for one more cycle instead; it ends at the first such edge where `sensor` is 0. `sensor` is ignored at every other edge. Reset `rst_n` (synchronous, active low) puts the light at the start of a fresh green phase.

Example: just after reset, `sensor` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `sig` = 2'b01, 2'b10, 2'b10, 2'b10, 2'b00, 2'b00, 2'b00, 2'b00, 2'b01, 2'b01, 2'b10, 2'b10 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
