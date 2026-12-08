Write a synthesizable Verilog module named `engine_313d53`.

Ports:
- input        clk
- input         rst
- input         ped
- output [1:0]  lamp

Sequential circuit (rising edge of `clk`, synchronous controls). It drives one road's light through the phases green (2 cycles), yellow (3 cycles) and red (3 cycles), then back to green. `lamp` is a 2-bit code: 2'b01 green, 2'b10 yellow, 2'b00 red. If `ped` is 1 at the rising edge that would end green (green has already shown for its 2 cycles), green is held for one more cycle instead; it ends at the first such edge where `ped` is 0. `ped` is ignored at every other edge. Reset `rst` (synchronous, active high) puts the light at the start of a fresh green phase.

Example: just after reset, `ped` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `lamp` = 2'b01, 2'b10, 2'b10, 2'b10, 2'b00, 2'b00, 2'b00, 2'b01, 2'b01, 2'b10, 2'b10, 2'b10 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
