Write a synthesizable Verilog module named `stage_5defd0`.

Ports:
- input        clk
- input         reset
- input         enable
- input         ld
- input  [5:0]  data
- output [5:0]  state

Implement an LFSR of 6 bits, registered on the rising edge of `clk`, with the current state driven on `state`. Priority on each edge: reset, then load (`ld`), then advance (`enable`). `reset` is a synchronous reset, active high: on an edge where it is active, `state` becomes 6'd51. Else, when `ld` is 1, `state` is loaded with `data` (regardless of `enable`). An advance happens only on edges where `enable` is 1.

Step rule. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 5 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 0, 2 and 5 of `state`.

Worked example: After a reset `state` = 6'b110011; three advancing edges then give 6'b100110, 6'b001100, 6'b011001.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
