Write a synthesizable Verilog module named `block_2e28d5`.

Ports:
- input        clk
- input         srst_n
- input         step
- input         set
- input  [7:0]  init
- output [7:0]  out

Behaviour: a 8-bit linear-feedback shift register whose state is the output `out`. All changes happen on the rising edge of `clk`. `srst_n` is a synchronous reset, active low: on an edge where it is active, `out` becomes 8'd209. Else, when `set` is 1, `out` is loaded with `init` (regardless of `step`). Otherwise, when `step` is 1 the register advances one step, and when `step` is 0 it holds its value. Fibonacci form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves, and bit 7 receives the feedback bit, the XOR of the current (pre-shift) bits 0 and 6 of `out`.

Example: After a reset `out` = 8'b11010001; three advancing edges then give 8'b01101000, 8'b10110100, 8'b01011010.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
