Write a synthesizable Verilog module named `logic_bd50ef`.

Ports:
- input  [25:0] din
- output [30:0] enc

This block is a combinational encoder for the Hamming (31,26) code with this exact codeword layout:
  - `enc[30]`: position 31, data bit `din[25]`
  - `enc[29]`: position 30, data bit `din[24]`
  - `enc[28]`: position 29, data bit `din[23]`
  - `enc[27]`: position 28, data bit `din[22]`
  - `enc[26]`: position 27, data bit `din[21]`
  - `enc[25]`: position 26, data bit `din[20]`
  - `enc[24]`: position 25, data bit `din[19]`
  - `enc[23]`: position 24, data bit `din[18]`
  - `enc[22]`: position 23, data bit `din[17]`
  - `enc[21]`: position 22, data bit `din[16]`
  - `enc[20]`: position 21, data bit `din[15]`
  - `enc[19]`: position 20, data bit `din[14]`
  - `enc[18]`: position 19, data bit `din[13]`
  - `enc[17]`: position 18, data bit `din[12]`
  - `enc[16]`: position 17, data bit `din[11]`
  - `enc[15]`: position 16, parity p16
  - `enc[14]`: position 15, data bit `din[10]`
  - `enc[13]`: position 14, data bit `din[9]`
  - `enc[12]`: position 13, data bit `din[8]`
  - `enc[11]`: position 12, data bit `din[7]`
  - `enc[10]`: position 11, data bit `din[6]`
  - `enc[9]`: position 10, data bit `din[5]`
  - `enc[8]`: position 9, data bit `din[4]`
  - `enc[7]`: position 8, parity p8
  - `enc[6]`: position 7, data bit `din[3]`
  - `enc[5]`: position 6, data bit `din[2]`
  - `enc[4]`: position 5, data bit `din[1]`
  - `enc[3]`: position 4, parity p4
  - `enc[2]`: position 3, data bit `din[0]`
  - `enc[1]`: position 2, parity p2
  - `enc[0]`: position 1, parity p1

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = din[0] ^ din[1] ^ din[3] ^ din[4] ^ din[6] ^ din[8] ^ din[10] ^ din[11] ^ din[13] ^ din[15] ^ din[17] ^ din[19] ^ din[21] ^ din[23] ^ din[25]
  - p2 = din[0] ^ din[2] ^ din[3] ^ din[5] ^ din[6] ^ din[9] ^ din[10] ^ din[12] ^ din[13] ^ din[16] ^ din[17] ^ din[20] ^ din[21] ^ din[24] ^ din[25]
  - p4 = din[1] ^ din[2] ^ din[3] ^ din[7] ^ din[8] ^ din[9] ^ din[10] ^ din[14] ^ din[15] ^ din[16] ^ din[17] ^ din[22] ^ din[23] ^ din[24] ^ din[25]
  - p8 = din[4] ^ din[5] ^ din[6] ^ din[7] ^ din[8] ^ din[9] ^ din[10] ^ din[18] ^ din[19] ^ din[20] ^ din[21] ^ din[22] ^ din[23] ^ din[24] ^ din[25]
  - p16 = din[11] ^ din[12] ^ din[13] ^ din[14] ^ din[15] ^ din[16] ^ din[17] ^ din[18] ^ din[19] ^ din[20] ^ din[21] ^ din[22] ^ din[23] ^ din[24] ^ din[25]

`enc` is the Hamming (31,26) codeword of the 26-bit message `din`: every data bit is copied to its position and every parity bit is computed from `din` as listed.

Example: din = 26'b10110000010011001011100010 gives enc = 31'b1011000001001100010111010011011.
