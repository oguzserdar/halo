Write a synthesizable Verilog module named `engine_fcea7d`.

Ports:
- input        clk
- input         srst_n
- input         step
- input         set
- input  [3:0]  init
- output [3:0]  out

Sequential circuit (rising edge of `clk`, all controls synchronous). `out` is a 4-bit register used as a linear-feedback shift register. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 3 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 0, 1 and 3 of `out`. `srst_n` is a synchronous reset, active low: on an edge where it is active, `out` becomes 4'd4. Else, when `set` is 1, `out` is loaded with `init` (regardless of `step`). When `step` is 0 (and no reset or load is active), `out` keeps its value.

After a reset `out` = 4'b0100; three advancing edges then give 4'b1000, 4'b0001, 4'b0011.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
