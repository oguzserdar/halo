Write a synthesizable Verilog module named `core_2c2755`.

Ports:
- input  [15:0] code
- output [10:0] data
- output        err
- output        ded

extended Hamming SECDED (16,11) decoder. Code positions are numbered as below; the bit layout is exactly:
  - `code[15]`: position 15, data bit `data[0]`
  - `code[14]`: position 14, data bit `data[1]`
  - `code[13]`: position 13, data bit `data[2]`
  - `code[12]`: position 12, data bit `data[3]`
  - `code[11]`: position 11, data bit `data[4]`
  - `code[10]`: position 10, data bit `data[5]`
  - `code[9]`: position 9, data bit `data[6]`
  - `code[8]`: position 8, parity p8
  - `code[7]`: position 7, data bit `data[7]`
  - `code[6]`: position 6, data bit `data[8]`
  - `code[5]`: position 5, data bit `data[9]`
  - `code[4]`: position 4, parity p4
  - `code[3]`: position 3, data bit `data[10]`
  - `code[2]`: position 2, parity p2
  - `code[1]`: position 1, parity p1
  - `code[0]`: position 0, overall parity p0

Parity equations (even parity: parity bit p<2^i> is the XOR of the data bits at the positions whose number has bit i set):
  - p1 = data[0] ^ data[2] ^ data[4] ^ data[6] ^ data[7] ^ data[9] ^ data[10]
  - p2 = data[0] ^ data[1] ^ data[4] ^ data[5] ^ data[7] ^ data[8] ^ data[10]
  - p4 = data[0] ^ data[1] ^ data[2] ^ data[3] ^ data[7] ^ data[8] ^ data[9]
  - p8 = data[0] ^ data[1] ^ data[2] ^ data[3] ^ data[4] ^ data[5] ^ data[6]
  - p0 = XOR of all 15 bits at positions 1..15 (so the whole 16-bit word has even parity)

`code` is a received extended Hamming SECDED (16,11) codeword, possibly corrupted. Let the syndrome s be the 4-bit XOR of the position numbers (1..15) of every 1 bit of `code` at positions 1..15; equivalently bit i of s is the XOR of all bits at positions whose number has bit i set, parity bits included. Let P be the XOR of all 16 bits of `code`.
  - P = 1: a single error is assumed. `err` = 1, `ded` = 0. If s != 0 the bit at position s is flipped before the data bits are read out; if s = 0 the error is in p0 and the data is unaffected.
  - P = 0 and s != 0: an uncorrectable double error. `err` = 0, `ded` = 1, and `data` is the received data bits unchanged.
  - P = 0 and s = 0: no error. `err` = 0, `ded` = 0, `data` is the received data bits.

Example: code = 16'b0011010110011100 gives data = 11'b10010101100, err = 0, ded = 1.
