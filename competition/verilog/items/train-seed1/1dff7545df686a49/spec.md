Write a synthesizable Verilog module named `logic_a24371`.

Ports:
- input        clk
- input         srst_n
- input         step
- output [5:0]  out

Behaviour: a 6-bit linear-feedback shift register whose state is the output `out`. All changes happen on the rising edge of `clk`. `srst_n` is a synchronous reset, active low: on an edge where it is active, `out` becomes 6'd56. Otherwise, when `step` is 1 the register advances one step, and when `step` is 0 it holds its value. Fibonacci form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves, and bit 5 receives the feedback bit, the XOR of the current (pre-shift) bits 0, 1 and 5 of `out`.

Example: After a reset `out` = 6'b111000; three advancing edges then give 6'b111100, 6'b111110, 6'b011111.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
