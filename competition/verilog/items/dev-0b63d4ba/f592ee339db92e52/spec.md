Write a synthesizable Verilog module named `block_d087da`.

Ports:
- input  [10:0] msg
- output [15:0] word

Purely combinational, no clock. It implements a extended Hamming SECDED (16,11) encoder. Codeword bit assignment:
  - `word[15]`: position 15, data bit `msg[10]`
  - `word[14]`: position 14, data bit `msg[9]`
  - `word[13]`: position 13, data bit `msg[8]`
  - `word[12]`: position 12, data bit `msg[7]`
  - `word[11]`: position 11, data bit `msg[6]`
  - `word[10]`: position 10, data bit `msg[5]`
  - `word[9]`: position 9, data bit `msg[4]`
  - `word[8]`: position 8, parity p8
  - `word[7]`: position 7, data bit `msg[3]`
  - `word[6]`: position 6, data bit `msg[2]`
  - `word[5]`: position 5, data bit `msg[1]`
  - `word[4]`: position 4, parity p4
  - `word[3]`: position 3, data bit `msg[0]`
  - `word[2]`: position 2, parity p2
  - `word[1]`: position 1, parity p1
  - `word[0]`: position 0, overall parity p0

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = msg[0] ^ msg[1] ^ msg[3] ^ msg[4] ^ msg[6] ^ msg[8] ^ msg[10]
  - p2 = msg[0] ^ msg[2] ^ msg[3] ^ msg[5] ^ msg[6] ^ msg[9] ^ msg[10]
  - p4 = msg[1] ^ msg[2] ^ msg[3] ^ msg[7] ^ msg[8] ^ msg[9] ^ msg[10]
  - p8 = msg[4] ^ msg[5] ^ msg[6] ^ msg[7] ^ msg[8] ^ msg[9] ^ msg[10]
  - p0 = XOR of all 15 bits at positions 1..15 (so the whole 16-bit word has even parity)

`word` is the extended Hamming SECDED (16,11) codeword of the 11-bit message `msg`: every data bit is copied to its position and every parity bit is computed from `msg` as listed.

Example: msg = 11'b00101100001 gives word = 16'b0010110100011110.
