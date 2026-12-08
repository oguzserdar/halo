Write a synthesizable Verilog module named `block_7a75b4`.

Ports:
- input        clk
- input         rst_n
- input         walk
- output [2:0]  lights

Sequential circuit (rising edge of `clk`, synchronous controls). It drives one road's light through the phases green (4 cycles), yellow (3 cycles) and red (3 cycles), then back to green. `lights` is one-hot: `lights` = 3'b001 for green, 3'b010 for yellow, 3'b100 for red. If `walk` is 1 at the rising edge that would end green (green has already shown for its 4 cycles), green is held for one more cycle instead; it ends at the first such edge where `walk` is 0. `walk` is ignored at every other edge. Reset `rst_n` (synchronous, active low) puts the light at the start of a fresh red phase.

Example: just after reset, `walk` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `lights` = 3'b100, 3'b100, 3'b001, 3'b001, 3'b001, 3'b001, 3'b001, 3'b001, 3'b010, 3'b010, 3'b010, 3'b100 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
