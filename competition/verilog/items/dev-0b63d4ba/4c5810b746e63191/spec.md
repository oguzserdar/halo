Write a synthesizable Verilog module named `cell_e4047d`.

Ports:
- input  [10:0] d
- output [14:0] c

Hamming (15,11) encoder. Code positions are numbered as below; the bit layout is exactly:
  - `c[14]`: position 15, data bit `d[10]`
  - `c[13]`: position 14, data bit `d[9]`
  - `c[12]`: position 13, data bit `d[8]`
  - `c[11]`: position 12, data bit `d[7]`
  - `c[10]`: position 11, data bit `d[6]`
  - `c[9]`: position 10, data bit `d[5]`
  - `c[8]`: position 9, data bit `d[4]`
  - `c[7]`: position 8, parity p8
  - `c[6]`: position 7, data bit `d[3]`
  - `c[5]`: position 6, data bit `d[2]`
  - `c[4]`: position 5, data bit `d[1]`
  - `c[3]`: position 4, parity p4
  - `c[2]`: position 3, data bit `d[0]`
  - `c[1]`: position 2, parity p2
  - `c[0]`: position 1, parity p1

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = d[0] ^ d[1] ^ d[3] ^ d[4] ^ d[6] ^ d[8] ^ d[10]
  - p2 = d[0] ^ d[2] ^ d[3] ^ d[5] ^ d[6] ^ d[9] ^ d[10]
  - p4 = d[1] ^ d[2] ^ d[3] ^ d[7] ^ d[8] ^ d[9] ^ d[10]
  - p8 = d[4] ^ d[5] ^ d[6] ^ d[7] ^ d[8] ^ d[9] ^ d[10]

`c` is the Hamming (15,11) codeword of the 11-bit message `d`: every data bit is copied to its position and every parity bit is computed from `d` as listed.

Example: d = 11'b10100011011 gives c = 15'b101000111010110.
