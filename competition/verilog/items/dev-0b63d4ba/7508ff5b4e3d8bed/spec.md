Write a synthesizable Verilog module named `logic_566535`.

Ports:
- input  [10:0] data
- output [15:0] code

This block is a combinational encoder for the extended Hamming SECDED (16,11) code with this exact codeword layout:
  - `code[15]`: position 0, overall parity p0
  - `code[14]`: position 1, parity p1
  - `code[13]`: position 2, parity p2
  - `code[12]`: position 3, data bit `data[0]`
  - `code[11]`: position 4, parity p4
  - `code[10]`: position 5, data bit `data[1]`
  - `code[9]`: position 6, data bit `data[2]`
  - `code[8]`: position 7, data bit `data[3]`
  - `code[7]`: position 8, parity p8
  - `code[6]`: position 9, data bit `data[4]`
  - `code[5]`: position 10, data bit `data[5]`
  - `code[4]`: position 11, data bit `data[6]`
  - `code[3]`: position 12, data bit `data[7]`
  - `code[2]`: position 13, data bit `data[8]`
  - `code[1]`: position 14, data bit `data[9]`
  - `code[0]`: position 15, data bit `data[10]`

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = data[0] ^ data[1] ^ data[3] ^ data[4] ^ data[6] ^ data[8] ^ data[10]
  - p2 = data[0] ^ data[2] ^ data[3] ^ data[5] ^ data[6] ^ data[9] ^ data[10]
  - p4 = data[1] ^ data[2] ^ data[3] ^ data[7] ^ data[8] ^ data[9] ^ data[10]
  - p8 = data[4] ^ data[5] ^ data[6] ^ data[7] ^ data[8] ^ data[9] ^ data[10]
  - p0 = XOR of all 15 bits at positions 1..15 (so the whole 16-bit word has even parity)

`code` is the extended Hamming SECDED (16,11) codeword of the 11-bit message `data`: every data bit is copied to its position and every parity bit is computed from `data` as listed.

Example: data = 11'b00101111100 gives code = 16'b1000101101110100.
