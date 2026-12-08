Write a synthesizable Verilog module named `unit_48ae4e`.

Ports:
- input        clk
- input         rst
- input         req
- output [1:0]  light

Sequential circuit (rising edge of `clk`, synchronous controls). It drives one road's light through the phases green (5 cycles), yellow (3 cycles) and red (3 cycles), then back to green. `light` is a 2-bit code: 2'b01 green, 2'b10 yellow, 2'b00 red. If `req` is 1 at the rising edge that would end green (green has already shown for its 5 cycles), green is held for one more cycle instead; it ends at the first such edge where `req` is 0. `req` is ignored at every other edge. Reset `rst` (synchronous, active high) puts the light at the start of a fresh red phase.

Example: just after reset, `req` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `light` = 2'b00, 2'b00, 2'b01, 2'b01, 2'b01, 2'b01, 2'b01, 2'b01, 2'b10, 2'b10, 2'b10, 2'b00 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
