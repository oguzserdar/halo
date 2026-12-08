Write a synthesizable Verilog module named `unit_2615f7`.

Ports:
- input  [5:0]  state
- input  [3:0]  din
- output [5:0]  next_state

Combinational logic only, no clock. `next_state` is the CRC register value after absorbing the data on `din` into the current value `state`. MSB-first (non-reflected) CRC with generator polynomial x^6 + x^2 + 1; the x^6 term is implied, so the 6-bit polynomial constant is 6'h5 (6'b000101). Start with r = `state`. The 4 data bits are folded in one at a time, `din[3]` first and `din[0]` last. For each data bit b: let f = r[5] XOR b; shift r left by one, dropping bit 5 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `next_state` is the final value of r.

For instance, when state is 6'b110011 and din is 4'b1010, next_state is 6'b101110.
