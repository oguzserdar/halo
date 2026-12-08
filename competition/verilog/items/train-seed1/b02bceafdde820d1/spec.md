Write a synthesizable Verilog module named `logic_c1aeec`.

Ports:
- input        clk
- input         rst_n
- input         walk
- output [2:0]  lights

Sequential circuit (rising edge of `clk`, synchronous controls). It drives one road's light through the phases green (3 cycles), yellow (1 cycles) and red (4 cycles), then back to green. `lights` is one-hot: `lights` = 3'b001 for green, 3'b010 for yellow, 3'b100 for red. If `walk` is 1 at a rising edge while the light is green, green ends at that edge: the light is yellow after it (its yellow phase starts there), however long green has lasted. `walk` is ignored in yellow and red. Reset `rst_n` (synchronous, active low) puts the light at the start of a fresh red phase.

Example: just after reset, `walk` = 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0 at successive rising edges gives `lights` = 3'b100, 3'b100, 3'b100, 3'b001, 3'b001, 3'b001, 3'b010, 3'b100, 3'b100, 3'b100, 3'b100, 3'b001 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
