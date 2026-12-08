Write a synthesizable Verilog module named `logic_73d982`.

Ports:
- input  [15:0] word
- output [10:0] msg
- output        fix
- output        dbl

This block is a combinational decoder for the extended Hamming SECDED (16,11) code with this exact codeword layout:
  - `word[15]`: position 0, overall parity p0
  - `word[14]`: position 1, parity p1
  - `word[13]`: position 2, parity p2
  - `word[12]`: position 3, data bit `msg[10]`
  - `word[11]`: position 4, parity p4
  - `word[10]`: position 5, data bit `msg[9]`
  - `word[9]`: position 6, data bit `msg[8]`
  - `word[8]`: position 7, data bit `msg[7]`
  - `word[7]`: position 8, parity p8
  - `word[6]`: position 9, data bit `msg[6]`
  - `word[5]`: position 10, data bit `msg[5]`
  - `word[4]`: position 11, data bit `msg[4]`
  - `word[3]`: position 12, data bit `msg[3]`
  - `word[2]`: position 13, data bit `msg[2]`
  - `word[1]`: position 14, data bit `msg[1]`
  - `word[0]`: position 15, data bit `msg[0]`

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = msg[0] ^ msg[2] ^ msg[4] ^ msg[6] ^ msg[7] ^ msg[9] ^ msg[10]
  - p2 = msg[0] ^ msg[1] ^ msg[4] ^ msg[5] ^ msg[7] ^ msg[8] ^ msg[10]
  - p4 = msg[0] ^ msg[1] ^ msg[2] ^ msg[3] ^ msg[7] ^ msg[8] ^ msg[9]
  - p8 = msg[0] ^ msg[1] ^ msg[2] ^ msg[3] ^ msg[4] ^ msg[5] ^ msg[6]
  - p0 = XOR of all 15 bits at positions 1..15 (so the whole 16-bit word has even parity)

`word` is a received extended Hamming SECDED (16,11) codeword, possibly corrupted. Let the syndrome s be the 4-bit XOR of the position numbers (1..15) of every 1 bit of `word` at positions 1..15; equivalently bit i of s is the XOR of all bits at positions whose number has bit i set, parity bits included. Let P be the XOR of all 16 bits of `word`.
  - P = 1: a single error is assumed. `fix` = 1, `dbl` = 0. If s != 0 the bit at position s is flipped before the data bits are read out; if s = 0 the error is in p0 and the data is unaffected.
  - P = 0 and s != 0: an uncorrectable double error. `fix` = 0, `dbl` = 1, and `msg` is the received data bits unchanged.
  - P = 0 and s = 0: no error. `fix` = 0, `dbl` = 0, `msg` is the received data bits.

Example: word = 16'b1100110101011110 gives msg = 11'b01011011110, fix = 0, dbl = 1.
