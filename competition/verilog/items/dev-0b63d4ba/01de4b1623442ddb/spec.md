Write a synthesizable Verilog module named `unit_77b9a2`.

Ports:
- input  [14:0] rx
- output [10:0] d
- output        corr

This block is a combinational decoder for the Hamming (15,11) code with this exact codeword layout:
  - `rx[14]`: position 1, parity p1
  - `rx[13]`: position 2, parity p2
  - `rx[12]`: position 3, data bit `d[0]`
  - `rx[11]`: position 4, parity p4
  - `rx[10]`: position 5, data bit `d[1]`
  - `rx[9]`: position 6, data bit `d[2]`
  - `rx[8]`: position 7, data bit `d[3]`
  - `rx[7]`: position 8, parity p8
  - `rx[6]`: position 9, data bit `d[4]`
  - `rx[5]`: position 10, data bit `d[5]`
  - `rx[4]`: position 11, data bit `d[6]`
  - `rx[3]`: position 12, data bit `d[7]`
  - `rx[2]`: position 13, data bit `d[8]`
  - `rx[1]`: position 14, data bit `d[9]`
  - `rx[0]`: position 15, data bit `d[10]`

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = d[0] ^ d[1] ^ d[3] ^ d[4] ^ d[6] ^ d[8] ^ d[10]
  - p2 = d[0] ^ d[2] ^ d[3] ^ d[5] ^ d[6] ^ d[9] ^ d[10]
  - p4 = d[1] ^ d[2] ^ d[3] ^ d[7] ^ d[8] ^ d[9] ^ d[10]
  - p8 = d[4] ^ d[5] ^ d[6] ^ d[7] ^ d[8] ^ d[9] ^ d[10]

`rx` is a received Hamming (15,11) codeword, possibly corrupted. Let the syndrome s be the 4-bit XOR of the position numbers (1..15) of every 1 bit of `rx` at positions 1..15; equivalently bit i of s is the XOR of all bits at positions whose number has bit i set, parity bits included. If s != 0, the bit at position s is assumed wrong and flipped before the data bits are read out, and `corr` = 1; if s = 0, `corr` = 0. `d` is the 11 data bits read from the corrected word.

Example: rx = 15'b011010010101011 gives d = 11'b11011100011, corr = 1.
