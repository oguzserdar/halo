Write a synthesizable Verilog module named `engine_c9d520`.

Ports:
- input  [4:0]  state
- input  [1:0]  din
- output [4:0]  next_state

Combinational logic only, no clock. `next_state` is the CRC register value after absorbing the data on `din` into the current value `state`. MSB-first (non-reflected) CRC with generator polynomial x^5 + x^4 + x^2 + 1; the x^5 term is implied, so the 5-bit polynomial constant is 5'h15 (5'b10101). Start with r = `state`. The 2 data bits are folded in one at a time, `din[1]` first and `din[0]` last. For each data bit b: let f = r[4] XOR b; shift r left by one, dropping bit 4 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `next_state` is the final value of r.

For instance, when state is 5'b10011 and din is 2'b11, next_state is 5'b11001.
