Write a synthesizable Verilog module named `core_464344`.

Ports:
- input  [3:0]  data
- output [7:0]  code

extended Hamming SECDED (8,4) encoder. Code positions are numbered as below; the bit layout is exactly:
  - `code[7]`: position 0, overall parity p0
  - `code[6]`: position 1, parity p1
  - `code[5]`: position 2, parity p2
  - `code[4]`: position 3, data bit `data[0]`
  - `code[3]`: position 4, parity p4
  - `code[2]`: position 5, data bit `data[1]`
  - `code[1]`: position 6, data bit `data[2]`
  - `code[0]`: position 7, data bit `data[3]`

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = data[0] ^ data[1] ^ data[3]
  - p2 = data[0] ^ data[2] ^ data[3]
  - p4 = data[1] ^ data[2] ^ data[3]
  - p0 = XOR of all 7 bits at positions 1..7 (so the whole 8-bit word has even parity)

`code` is the extended Hamming SECDED (8,4) codeword of the 4-bit message `data`: every data bit is copied to its position and every parity bit is computed from `data` as listed.

Example: data = 4'b1001 gives code = 8'b10011001.
