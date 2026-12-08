Write a synthesizable Verilog module named `block_953335`.

Ports:
- input        clk
- input         srst
- input         step
- input         set
- input  [8:0]  init
- output [8:0]  out

Sequential circuit (rising edge of `clk`, all controls synchronous). `out` is a 9-bit register used as a linear-feedback shift register. Fibonacci form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves, and bit 8 receives the feedback bit, the XOR of the current (pre-shift) bits 0 and 1 of `out`. `srst` is a synchronous reset, active high: on an edge where it is active, `out` becomes 9'd176. Else, when `set` is 1, `out` is loaded with `init` (regardless of `step`). When `step` is 0 (and no reset or load is active), `out` keeps its value.

After a reset `out` = 9'b010110000; three advancing edges then give 9'b001011000, 9'b000101100, 9'b000010110.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
