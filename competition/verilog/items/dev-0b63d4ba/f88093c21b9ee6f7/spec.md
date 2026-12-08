Write a synthesizable Verilog module named `block_977c35`.

Ports:
- input  [14:0] c_in
- output [10:0] d_out
- output        se

This block is a combinational decoder for the Hamming (15,11) code with this exact codeword layout:
  - `c_in[14]`: position 1, parity p1
  - `c_in[13]`: position 2, parity p2
  - `c_in[12]`: position 3, data bit `d_out[10]`
  - `c_in[11]`: position 4, parity p4
  - `c_in[10]`: position 5, data bit `d_out[9]`
  - `c_in[9]`: position 6, data bit `d_out[8]`
  - `c_in[8]`: position 7, data bit `d_out[7]`
  - `c_in[7]`: position 8, parity p8
  - `c_in[6]`: position 9, data bit `d_out[6]`
  - `c_in[5]`: position 10, data bit `d_out[5]`
  - `c_in[4]`: position 11, data bit `d_out[4]`
  - `c_in[3]`: position 12, data bit `d_out[3]`
  - `c_in[2]`: position 13, data bit `d_out[2]`
  - `c_in[1]`: position 14, data bit `d_out[1]`
  - `c_in[0]`: position 15, data bit `d_out[0]`

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = d_out[0] ^ d_out[2] ^ d_out[4] ^ d_out[6] ^ d_out[7] ^ d_out[9] ^ d_out[10]
  - p2 = d_out[0] ^ d_out[1] ^ d_out[4] ^ d_out[5] ^ d_out[7] ^ d_out[8] ^ d_out[10]
  - p4 = d_out[0] ^ d_out[1] ^ d_out[2] ^ d_out[3] ^ d_out[7] ^ d_out[8] ^ d_out[9]
  - p8 = d_out[0] ^ d_out[1] ^ d_out[2] ^ d_out[3] ^ d_out[4] ^ d_out[5] ^ d_out[6]

`c_in` is a received Hamming (15,11) codeword, possibly corrupted. Let the syndrome s be the 4-bit XOR of the position numbers (1..15) of every 1 bit of `c_in` at positions 1..15; equivalently bit i of s is the XOR of all bits at positions whose number has bit i set, parity bits included. If s != 0, the bit at position s is assumed wrong and flipped before the data bits are read out, and `se` = 1; if s = 0, `se` = 0. `d_out` is the 11 data bits read from the corrected word.

Example: c_in = 15'b011001101111011 gives d_out = 11'b11111111011, se = 1.
