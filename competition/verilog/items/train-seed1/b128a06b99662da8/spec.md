Write a synthesizable Verilog module named `unit_0ad149`.

Ports:
- input        clk
- input         rst
- input         ped
- output [2:0]  lamp

Sequential circuit (rising edge of `clk`, synchronous controls). It drives one road's light through the phases green (3 cycles), yellow (3 cycles) and red (2 cycles), then back to green. `lamp` is one-hot: `lamp` = 3'b001 for green, 3'b010 for yellow, 3'b100 for red. If `ped` is 1 at the rising edge that would end green (green has already shown for its 3 cycles), green is held for one more cycle instead; it ends at the first such edge where `ped` is 0. `ped` is ignored at every other edge. Reset `rst` (synchronous, active high) puts the light at the start of a fresh green phase.

Example: just after reset, `ped` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `lamp` = 3'b001, 3'b001, 3'b001, 3'b010, 3'b010, 3'b010, 3'b100, 3'b100, 3'b001, 3'b001, 3'b001, 3'b010 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
