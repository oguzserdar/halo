Write a synthesizable Verilog module named `block_18aa58`.

Ports:
- input        clk
- input         reset
- input         enable
- output [3:0]  state

Implement an LFSR of 4 bits, registered on the rising edge of `clk`, with the current state driven on `state`. Priority on each edge: reset, then advance (`enable`). `reset` is a synchronous reset, active high: on an edge where it is active, `state` becomes 4'd15. An advance happens only on edges where `enable` is 1.

Step rule. Fibonacci form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves, and bit 3 receives the feedback bit, the XOR of the current (pre-shift) bits 0 and 1 of `state`.

Worked example: After a reset `state` = 4'b1111; three advancing edges then give 4'b0111, 4'b0011, 4'b0001.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
