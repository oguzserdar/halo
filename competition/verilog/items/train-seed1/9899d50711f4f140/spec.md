Write a synthesizable Verilog module named `core_98aec1`.

Ports:
- input        clk
- input         clr
- input         ce
- input         wr
- input  [9:0]  d
- output [9:0]  value

Sequential circuit (rising edge of `clk`, all controls synchronous). `value` is a 10-bit register used as a linear-feedback shift register. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 9 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 3 and 9 of `value`. `clr` is a synchronous reset, active high: on an edge where it is active, `value` becomes 10'd422. Else, when `wr` is 1, `value` is loaded with `d` (regardless of `ce`). When `ce` is 0 (and no reset or load is active), `value` keeps its value.

After a reset `value` = 10'b0110100110; three advancing edges then give 10'b1101001100, 10'b1010011000, 10'b0100110000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
