Write a synthesizable Verilog module named `logic_c285ac`.

Ports:
- input        clk
- input         rst_n
- input         req
- output [2:0]  light

Sequential circuit (rising edge of `clk`, synchronous controls). It drives one road's light through the phases green (5 cycles), yellow (2 cycles) and red (2 cycles), then back to green. `light` is one-hot: `light` = 3'b001 for green, 3'b010 for yellow, 3'b100 for red. If `req` is 1 at the rising edge that would end green (green has already shown for its 5 cycles), green is held for one more cycle instead; it ends at the first such edge where `req` is 0. `req` is ignored at every other edge. Reset `rst_n` (synchronous, active low) puts the light at the start of a fresh green phase.

Example: just after reset, `req` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `light` = 3'b001, 3'b001, 3'b001, 3'b001, 3'b010, 3'b010, 3'b100, 3'b100, 3'b001, 3'b001, 3'b001, 3'b001 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
