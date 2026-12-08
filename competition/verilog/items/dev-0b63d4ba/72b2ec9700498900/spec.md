Write a synthesizable Verilog module named `stage_db8f43`.

Ports:
- input  [25:0] data
- output [30:0] code

This block is a combinational encoder for the Hamming (31,26) code with this exact codeword layout:
  - `code[30]`: position 1, parity p1
  - `code[29]`: position 2, parity p2
  - `code[28]`: position 3, data bit `data[0]`
  - `code[27]`: position 4, parity p4
  - `code[26]`: position 5, data bit `data[1]`
  - `code[25]`: position 6, data bit `data[2]`
  - `code[24]`: position 7, data bit `data[3]`
  - `code[23]`: position 8, parity p8
  - `code[22]`: position 9, data bit `data[4]`
  - `code[21]`: position 10, data bit `data[5]`
  - `code[20]`: position 11, data bit `data[6]`
  - `code[19]`: position 12, data bit `data[7]`
  - `code[18]`: position 13, data bit `data[8]`
  - `code[17]`: position 14, data bit `data[9]`
  - `code[16]`: position 15, data bit `data[10]`
  - `code[15]`: position 16, parity p16
  - `code[14]`: position 17, data bit `data[11]`
  - `code[13]`: position 18, data bit `data[12]`
  - `code[12]`: position 19, data bit `data[13]`
  - `code[11]`: position 20, data bit `data[14]`
  - `code[10]`: position 21, data bit `data[15]`
  - `code[9]`: position 22, data bit `data[16]`
  - `code[8]`: position 23, data bit `data[17]`
  - `code[7]`: position 24, data bit `data[18]`
  - `code[6]`: position 25, data bit `data[19]`
  - `code[5]`: position 26, data bit `data[20]`
  - `code[4]`: position 27, data bit `data[21]`
  - `code[3]`: position 28, data bit `data[22]`
  - `code[2]`: position 29, data bit `data[23]`
  - `code[1]`: position 30, data bit `data[24]`
  - `code[0]`: position 31, data bit `data[25]`

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = data[0] ^ data[1] ^ data[3] ^ data[4] ^ data[6] ^ data[8] ^ data[10] ^ data[11] ^ data[13] ^ data[15] ^ data[17] ^ data[19] ^ data[21] ^ data[23] ^ data[25]
  - p2 = data[0] ^ data[2] ^ data[3] ^ data[5] ^ data[6] ^ data[9] ^ data[10] ^ data[12] ^ data[13] ^ data[16] ^ data[17] ^ data[20] ^ data[21] ^ data[24] ^ data[25]
  - p4 = data[1] ^ data[2] ^ data[3] ^ data[7] ^ data[8] ^ data[9] ^ data[10] ^ data[14] ^ data[15] ^ data[16] ^ data[17] ^ data[22] ^ data[23] ^ data[24] ^ data[25]
  - p8 = data[4] ^ data[5] ^ data[6] ^ data[7] ^ data[8] ^ data[9] ^ data[10] ^ data[18] ^ data[19] ^ data[20] ^ data[21] ^ data[22] ^ data[23] ^ data[24] ^ data[25]
  - p16 = data[11] ^ data[12] ^ data[13] ^ data[14] ^ data[15] ^ data[16] ^ data[17] ^ data[18] ^ data[19] ^ data[20] ^ data[21] ^ data[22] ^ data[23] ^ data[24] ^ data[25]

`code` is the Hamming (31,26) codeword of the 26-bit message `data`: every data bit is copied to its position and every parity bit is computed from `data` as listed.

Example: data = 26'b10010101111001011100100000 gives code = 31'b1000000001001110010011110101001.
