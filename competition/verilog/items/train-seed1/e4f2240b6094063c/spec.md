Write a synthesizable Verilog module named `engine_4ff7bb`.

Ports:
- input        clk
- input         reset_n
- input         enable
- output [8:0]  state

Implement an LFSR of 9 bits, registered on the rising edge of `clk`, with the current state driven on `state`. Priority on each edge: reset, then advance (`enable`). `reset_n` is a synchronous reset, active low: on an edge where it is active, `state` becomes 9'd492. An advance happens only on edges where `enable` is 1.

Step rule. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 8 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 6, 7 and 8 of `state`.

Worked example: After a reset `state` = 9'b111101100; three advancing edges then give 9'b111011001, 9'b110110011, 9'b101100110.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
