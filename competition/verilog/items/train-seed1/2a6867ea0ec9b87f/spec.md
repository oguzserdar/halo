Write a synthesizable Verilog module named `logic_02c5e5`.

Ports:
- input        clk
- input         rst
- input         walk
- output [2:0]  lights

Sequential circuit (rising edge of `clk`, synchronous controls). It drives one road's light through the phases green (3 cycles), yellow (1 cycles) and red (3 cycles), then back to green. `lights` is one-hot: `lights` = 3'b001 for green, 3'b010 for yellow, 3'b100 for red. If `walk` is 1 at the rising edge that would end green (green has already shown for its 3 cycles), green is held for one more cycle instead; it ends at the first such edge where `walk` is 0. `walk` is ignored at every other edge. Reset `rst` (synchronous, active high) puts the light at the start of a fresh green phase.

Example: just after reset, `walk` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `lights` = 3'b001, 3'b001, 3'b001, 3'b010, 3'b100, 3'b100, 3'b100, 3'b001, 3'b001, 3'b001, 3'b010, 3'b100 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
