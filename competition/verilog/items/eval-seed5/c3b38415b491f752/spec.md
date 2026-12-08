Write a synthesizable Verilog module named `logic_d114a0`.

Ports:
- input  [10:0] din
- output [14:0] enc

Purely combinational, no clock. It implements a Hamming (15,11) encoder. Codeword bit assignment:
  - `enc[14]`: position 15, data bit `din[0]`
  - `enc[13]`: position 14, data bit `din[1]`
  - `enc[12]`: position 13, data bit `din[2]`
  - `enc[11]`: position 12, data bit `din[3]`
  - `enc[10]`: position 11, data bit `din[4]`
  - `enc[9]`: position 10, data bit `din[5]`
  - `enc[8]`: position 9, data bit `din[6]`
  - `enc[7]`: position 8, parity p8
  - `enc[6]`: position 7, data bit `din[7]`
  - `enc[5]`: position 6, data bit `din[8]`
  - `enc[4]`: position 5, data bit `din[9]`
  - `enc[3]`: position 4, parity p4
  - `enc[2]`: position 3, data bit `din[10]`
  - `enc[1]`: position 2, parity p2
  - `enc[0]`: position 1, parity p1

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = din[0] ^ din[2] ^ din[4] ^ din[6] ^ din[7] ^ din[9] ^ din[10]
  - p2 = din[0] ^ din[1] ^ din[4] ^ din[5] ^ din[7] ^ din[8] ^ din[10]
  - p4 = din[0] ^ din[1] ^ din[2] ^ din[3] ^ din[7] ^ din[8] ^ din[9]
  - p8 = din[0] ^ din[1] ^ din[2] ^ din[3] ^ din[4] ^ din[5] ^ din[6]

`enc` is the Hamming (15,11) codeword of the 11-bit message `din`: every data bit is copied to its position and every parity bit is computed from `din` as listed.

Example: din = 11'b01001000100 gives enc = 15'b001000100010001.
