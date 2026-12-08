Write a synthesizable Verilog module named `unit_aaa591`.

Ports:
- input        clk
- input         reset_n
- input         enable
- output [7:0]  state

Implement an LFSR of 8 bits, registered on the rising edge of `clk`, with the current state driven on `state`. Priority on each edge: reset, then advance (`enable`). `reset_n` is a synchronous reset, active low: on an edge where it is active, `state` becomes 8'd152. An advance happens only on edges where `enable` is 1.

Step rule. Fibonacci form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves, and bit 7 receives the feedback bit, the XOR of the current (pre-shift) bits 0, 1 and 4 of `state`.

Worked example: After a reset `state` = 8'b10011000; three advancing edges then give 8'b11001100, 8'b01100110, 8'b10110011.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
