Write a synthesizable Verilog module named `logic_94566b`.

Ports:
- input  [6:0]  code
- output [3:0]  data
- output        err

Hamming (7,4) decoder. Code positions are numbered as below; the bit layout is exactly:
  - `code[6]`: position 7, data bit `data[3]`
  - `code[5]`: position 6, data bit `data[2]`
  - `code[4]`: position 5, data bit `data[1]`
  - `code[3]`: position 4, parity p4
  - `code[2]`: position 3, data bit `data[0]`
  - `code[1]`: position 2, parity p2
  - `code[0]`: position 1, parity p1

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = data[0] ^ data[1] ^ data[3]
  - p2 = data[0] ^ data[2] ^ data[3]
  - p4 = data[1] ^ data[2] ^ data[3]

`code` is a received Hamming (7,4) codeword, possibly corrupted. Let the syndrome s be the 3-bit XOR of the position numbers (1..7) of every 1 bit of `code` at positions 1..7; equivalently bit i of s is the XOR of all bits at positions whose number has bit i set, parity bits included. If s != 0, the bit at position s is assumed wrong and flipped before the data bits are read out, and `err` = 1; if s = 0, `err` = 0. `data` is the 4 data bits read from the corrected word.

Example: code = 7'b1110010 gives data = 4'b1010, err = 1.
