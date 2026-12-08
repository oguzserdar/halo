Write a synthesizable Verilog module named `core_2f16f9`.

Ports:
- input        clk
- input         rst_n
- input         sensor
- output [2:0]  sig

Sequential circuit (rising edge of `clk`, synchronous controls). It drives one road's light through the phases green (2 cycles), yellow (3 cycles) and red (4 cycles), then back to green. `sig` is one-hot: `sig` = 3'b001 for green, 3'b010 for yellow, 3'b100 for red. If `sensor` is 1 at the rising edge that would end green (green has already shown for its 2 cycles), green is held for one more cycle instead; it ends at the first such edge where `sensor` is 0. `sensor` is ignored at every other edge. Reset `rst_n` (synchronous, active low) puts the light at the start of a fresh red phase.

Example: just after reset, `sensor` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `sig` = 3'b100, 3'b100, 3'b100, 3'b001, 3'b001, 3'b010, 3'b010, 3'b010, 3'b100, 3'b100, 3'b100, 3'b100 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
