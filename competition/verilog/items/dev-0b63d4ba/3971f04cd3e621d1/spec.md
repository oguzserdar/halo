Write a synthesizable Verilog module named `block_d7b508`.

Ports:
- input  [6:0]  word
- output [3:0]  msg
- output        fix

This block is a combinational decoder for the Hamming (7,4) code with this exact codeword layout:
  - `word[6]`: position 1, parity p1
  - `word[5]`: position 2, parity p2
  - `word[4]`: position 3, data bit `msg[0]`
  - `word[3]`: position 4, parity p4
  - `word[2]`: position 5, data bit `msg[1]`
  - `word[1]`: position 6, data bit `msg[2]`
  - `word[0]`: position 7, data bit `msg[3]`

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = msg[0] ^ msg[1] ^ msg[3]
  - p2 = msg[0] ^ msg[2] ^ msg[3]
  - p4 = msg[1] ^ msg[2] ^ msg[3]

`word` is a received Hamming (7,4) codeword, possibly corrupted. Let the syndrome s be the 3-bit XOR of the position numbers (1..7) of every 1 bit of `word` at positions 1..7; equivalently bit i of s is the XOR of all bits at positions whose number has bit i set, parity bits included. If s != 0, the bit at position s is assumed wrong and flipped before the data bits are read out, and `fix` = 1; if s = 0, `fix` = 0. `msg` is the 4 data bits read from the corrected word.

Example: word = 7'b1010001 gives msg = 4'b1011, fix = 1.
