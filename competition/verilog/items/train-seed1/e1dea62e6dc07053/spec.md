Write a synthesizable Verilog module named `stage_cc7592`.

Ports:
- input        clk
- input         rst_n
- input         req
- output [1:0]  light

Sequential circuit (rising edge of `clk`, synchronous controls). It drives one road's light through the phases green (5 cycles), yellow (3 cycles) and red (3 cycles), then back to green. `light` is a 2-bit code: 2'b01 green, 2'b10 yellow, 2'b00 red. If `req` is 1 at a rising edge while the light is green, green ends at that edge: the light is yellow after it (its yellow phase starts there), however long green has lasted. `req` is ignored in yellow and red. Reset `rst_n` (synchronous, active low) puts the light at the start of a fresh green phase.

Example: just after reset, `req` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `light` = 2'b01, 2'b01, 2'b10, 2'b10, 2'b10, 2'b00, 2'b00, 2'b00, 2'b01, 2'b01, 2'b01, 2'b01 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
