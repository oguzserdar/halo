Write a synthesizable Verilog module named `core_0116c8`.

Ports:
- input  [30:0] c_in
- output [25:0] d_out
- output        se

This block is a combinational decoder for the Hamming (31,26) code with this exact codeword layout:
  - `c_in[30]`: position 1, parity p1
  - `c_in[29]`: position 2, parity p2
  - `c_in[28]`: position 3, data bit `d_out[25]`
  - `c_in[27]`: position 4, parity p4
  - `c_in[26]`: position 5, data bit `d_out[24]`
  - `c_in[25]`: position 6, data bit `d_out[23]`
  - `c_in[24]`: position 7, data bit `d_out[22]`
  - `c_in[23]`: position 8, parity p8
  - `c_in[22]`: position 9, data bit `d_out[21]`
  - `c_in[21]`: position 10, data bit `d_out[20]`
  - `c_in[20]`: position 11, data bit `d_out[19]`
  - `c_in[19]`: position 12, data bit `d_out[18]`
  - `c_in[18]`: position 13, data bit `d_out[17]`
  - `c_in[17]`: position 14, data bit `d_out[16]`
  - `c_in[16]`: position 15, data bit `d_out[15]`
  - `c_in[15]`: position 16, parity p16
  - `c_in[14]`: position 17, data bit `d_out[14]`
  - `c_in[13]`: position 18, data bit `d_out[13]`
  - `c_in[12]`: position 19, data bit `d_out[12]`
  - `c_in[11]`: position 20, data bit `d_out[11]`
  - `c_in[10]`: position 21, data bit `d_out[10]`
  - `c_in[9]`: position 22, data bit `d_out[9]`
  - `c_in[8]`: position 23, data bit `d_out[8]`
  - `c_in[7]`: position 24, data bit `d_out[7]`
  - `c_in[6]`: position 25, data bit `d_out[6]`
  - `c_in[5]`: position 26, data bit `d_out[5]`
  - `c_in[4]`: position 27, data bit `d_out[4]`
  - `c_in[3]`: position 28, data bit `d_out[3]`
  - `c_in[2]`: position 29, data bit `d_out[2]`
  - `c_in[1]`: position 30, data bit `d_out[1]`
  - `c_in[0]`: position 31, data bit `d_out[0]`

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = d_out[0] ^ d_out[2] ^ d_out[4] ^ d_out[6] ^ d_out[8] ^ d_out[10] ^ d_out[12] ^ d_out[14] ^ d_out[15] ^ d_out[17] ^ d_out[19] ^ d_out[21] ^ d_out[22] ^ d_out[24] ^ d_out[25]
  - p2 = d_out[0] ^ d_out[1] ^ d_out[4] ^ d_out[5] ^ d_out[8] ^ d_out[9] ^ d_out[12] ^ d_out[13] ^ d_out[15] ^ d_out[16] ^ d_out[19] ^ d_out[20] ^ d_out[22] ^ d_out[23] ^ d_out[25]
  - p4 = d_out[0] ^ d_out[1] ^ d_out[2] ^ d_out[3] ^ d_out[8] ^ d_out[9] ^ d_out[10] ^ d_out[11] ^ d_out[15] ^ d_out[16] ^ d_out[17] ^ d_out[18] ^ d_out[22] ^ d_out[23] ^ d_out[24]
  - p8 = d_out[0] ^ d_out[1] ^ d_out[2] ^ d_out[3] ^ d_out[4] ^ d_out[5] ^ d_out[6] ^ d_out[7] ^ d_out[15] ^ d_out[16] ^ d_out[17] ^ d_out[18] ^ d_out[19] ^ d_out[20] ^ d_out[21]
  - p16 = d_out[0] ^ d_out[1] ^ d_out[2] ^ d_out[3] ^ d_out[4] ^ d_out[5] ^ d_out[6] ^ d_out[7] ^ d_out[8] ^ d_out[9] ^ d_out[10] ^ d_out[11] ^ d_out[12] ^ d_out[13] ^ d_out[14]

`c_in` is a received Hamming (31,26) codeword, possibly corrupted. Let the syndrome s be the 5-bit XOR of the position numbers (1..31) of every 1 bit of `c_in` at positions 1..31; equivalently bit i of s is the XOR of all bits at positions whose number has bit i set, parity bits included. If s != 0, the bit at position s is assumed wrong and flipped before the data bits are read out, and `se` = 1; if s = 0, `se` = 0. `d_out` is the 26 data bits read from the corrected word.

Example: c_in = 31'b0010110100000011000010111101000 gives d_out = 26'b11100000001010010111101000, se = 1.
