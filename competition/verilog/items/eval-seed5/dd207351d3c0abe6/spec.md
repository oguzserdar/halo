Write a synthesizable Verilog module named `block_f401ad`.

Ports:
- input  [30:0] rx
- output [25:0] d
- output        corr

Purely combinational, no clock. It implements a Hamming (31,26) decoder. Codeword bit assignment:
  - `rx[30]`: position 31, data bit `d[25]`
  - `rx[29]`: position 30, data bit `d[24]`
  - `rx[28]`: position 29, data bit `d[23]`
  - `rx[27]`: position 28, data bit `d[22]`
  - `rx[26]`: position 27, data bit `d[21]`
  - `rx[25]`: position 26, data bit `d[20]`
  - `rx[24]`: position 25, data bit `d[19]`
  - `rx[23]`: position 24, data bit `d[18]`
  - `rx[22]`: position 23, data bit `d[17]`
  - `rx[21]`: position 22, data bit `d[16]`
  - `rx[20]`: position 21, data bit `d[15]`
  - `rx[19]`: position 20, data bit `d[14]`
  - `rx[18]`: position 19, data bit `d[13]`
  - `rx[17]`: position 18, data bit `d[12]`
  - `rx[16]`: position 17, data bit `d[11]`
  - `rx[15]`: position 16, parity p16
  - `rx[14]`: position 15, data bit `d[10]`
  - `rx[13]`: position 14, data bit `d[9]`
  - `rx[12]`: position 13, data bit `d[8]`
  - `rx[11]`: position 12, data bit `d[7]`
  - `rx[10]`: position 11, data bit `d[6]`
  - `rx[9]`: position 10, data bit `d[5]`
  - `rx[8]`: position 9, data bit `d[4]`
  - `rx[7]`: position 8, parity p8
  - `rx[6]`: position 7, data bit `d[3]`
  - `rx[5]`: position 6, data bit `d[2]`
  - `rx[4]`: position 5, data bit `d[1]`
  - `rx[3]`: position 4, parity p4
  - `rx[2]`: position 3, data bit `d[0]`
  - `rx[1]`: position 2, parity p2
  - `rx[0]`: position 1, parity p1

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = d[0] ^ d[1] ^ d[3] ^ d[4] ^ d[6] ^ d[8] ^ d[10] ^ d[11] ^ d[13] ^ d[15] ^ d[17] ^ d[19] ^ d[21] ^ d[23] ^ d[25]
  - p2 = d[0] ^ d[2] ^ d[3] ^ d[5] ^ d[6] ^ d[9] ^ d[10] ^ d[12] ^ d[13] ^ d[16] ^ d[17] ^ d[20] ^ d[21] ^ d[24] ^ d[25]
  - p4 = d[1] ^ d[2] ^ d[3] ^ d[7] ^ d[8] ^ d[9] ^ d[10] ^ d[14] ^ d[15] ^ d[16] ^ d[17] ^ d[22] ^ d[23] ^ d[24] ^ d[25]
  - p8 = d[4] ^ d[5] ^ d[6] ^ d[7] ^ d[8] ^ d[9] ^ d[10] ^ d[18] ^ d[19] ^ d[20] ^ d[21] ^ d[22] ^ d[23] ^ d[24] ^ d[25]
  - p16 = d[11] ^ d[12] ^ d[13] ^ d[14] ^ d[15] ^ d[16] ^ d[17] ^ d[18] ^ d[19] ^ d[20] ^ d[21] ^ d[22] ^ d[23] ^ d[24] ^ d[25]

`rx` is a received Hamming (31,26) codeword, possibly corrupted. Let the syndrome s be the 5-bit XOR of the position numbers (1..31) of every 1 bit of `rx` at positions 1..31; equivalently bit i of s is the XOR of all bits at positions whose number has bit i set, parity bits included. If s != 0, the bit at position s is assumed wrong and flipped before the data bits are read out, and `corr` = 1; if s = 0, `corr` = 0. `d` is the 26 data bits read from the corrected word.

Example: rx = 31'b1100011000111111100101101000011 gives d = 26'b11000110001111110010110000, corr = 1.
