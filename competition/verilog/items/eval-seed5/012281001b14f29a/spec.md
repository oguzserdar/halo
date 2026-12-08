Write a synthesizable Verilog module named `cell_94f44b`.

Ports:
- input  [3:0]  data
- output [6:0]  code

This block is a combinational encoder for the Hamming (7,4) code with this exact codeword layout:
  - `code[6]`: position 7, data bit `data[0]`
  - `code[5]`: position 6, data bit `data[1]`
  - `code[4]`: position 5, data bit `data[2]`
  - `code[3]`: position 4, parity p4
  - `code[2]`: position 3, data bit `data[3]`
  - `code[1]`: position 2, parity p2
  - `code[0]`: position 1, parity p1

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = data[0] ^ data[2] ^ data[3]
  - p2 = data[0] ^ data[1] ^ data[3]
  - p4 = data[0] ^ data[1] ^ data[2]

`code` is the Hamming (7,4) codeword of the 4-bit message `data`: every data bit is copied to its position and every parity bit is computed from `data` as listed.

Example: data = 4'b1101 gives code = 7'b1010101.
