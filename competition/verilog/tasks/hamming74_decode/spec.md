Write a synthesizable Verilog module named `hamming74_decode`, a single-error-correcting Hamming(7,4) decoder.

Ports:
- input  [6:0] c
- output [3:0] d
- output       err
- output [2:0] syn

Behaviour (purely combinational). Bit c[k] is Hamming position k+1, laid out as {d3, d2, d1, p4, d0, p2, p1} from c[6] down to c[0] (p1 at c[0], p2 at c[1], d0 at c[2], p4 at c[3], d1 at c[4], d2 at c[5], d3 at c[6]).
- Syndrome bits: s1 = c[0]^c[2]^c[4]^c[6], s2 = c[1]^c[2]^c[5]^c[6], s4 = c[3]^c[4]^c[5]^c[6]; syn = {s4, s2, s1}.
- err = 1 when syn != 0, else 0.
- When syn != 0, the bit at Hamming position syn (that is c[syn-1]) is assumed flipped and is corrected before the data is read.
- d = {d3, d2, d1, d0} read from the corrected word.
