Write a synthesizable Verilog module named `block_484271`.

Ports:
- input  [3:0]  msg
- output [7:0]  word

extended Hamming SECDED (8,4) encoder. Code positions are numbered as below; the bit layout is exactly:
  - `word[7]`: position 7, data bit `msg[0]`
  - `word[6]`: position 6, data bit `msg[1]`
  - `word[5]`: position 5, data bit `msg[2]`
  - `word[4]`: position 4, parity p4
  - `word[3]`: position 3, data bit `msg[3]`
  - `word[2]`: position 2, parity p2
  - `word[1]`: position 1, parity p1
  - `word[0]`: position 0, overall parity p0

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = msg[0] ^ msg[2] ^ msg[3]
  - p2 = msg[0] ^ msg[1] ^ msg[3]
  - p4 = msg[0] ^ msg[1] ^ msg[2]
  - p0 = XOR of all 7 bits at positions 1..7 (so the whole 8-bit word has even parity)

`word` is the extended Hamming SECDED (8,4) codeword of the 4-bit message `msg`: every data bit is copied to its position and every parity bit is computed from `msg` as listed.

Example: msg = 4'b0100 gives word = 8'b00110011.
