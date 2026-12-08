Write a synthesizable Verilog module named `unit_fc073d`.

Ports:
- input  [10:0] d
- output [15:0] c

This block is a combinational encoder for the extended Hamming SECDED (16,11) code with this exact codeword layout:
  - `c[15]`: position 0, overall parity p0
  - `c[14]`: position 1, parity p1
  - `c[13]`: position 2, parity p2
  - `c[12]`: position 3, data bit `d[10]`
  - `c[11]`: position 4, parity p4
  - `c[10]`: position 5, data bit `d[9]`
  - `c[9]`: position 6, data bit `d[8]`
  - `c[8]`: position 7, data bit `d[7]`
  - `c[7]`: position 8, parity p8
  - `c[6]`: position 9, data bit `d[6]`
  - `c[5]`: position 10, data bit `d[5]`
  - `c[4]`: position 11, data bit `d[4]`
  - `c[3]`: position 12, data bit `d[3]`
  - `c[2]`: position 13, data bit `d[2]`
  - `c[1]`: position 14, data bit `d[1]`
  - `c[0]`: position 15, data bit `d[0]`

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = d[0] ^ d[2] ^ d[4] ^ d[6] ^ d[7] ^ d[9] ^ d[10]
  - p2 = d[0] ^ d[1] ^ d[4] ^ d[5] ^ d[7] ^ d[8] ^ d[10]
  - p4 = d[0] ^ d[1] ^ d[2] ^ d[3] ^ d[7] ^ d[8] ^ d[9]
  - p8 = d[0] ^ d[1] ^ d[2] ^ d[3] ^ d[4] ^ d[5] ^ d[6]
  - p0 = XOR of all 15 bits at positions 1..15 (so the whole 16-bit word has even parity)

`c` is the extended Hamming SECDED (16,11) codeword of the 11-bit message `d`: every data bit is copied to its position and every parity bit is computed from `d` as listed.

Example: d = 11'b11100000001 gives c = 16'b0111111010000001.
