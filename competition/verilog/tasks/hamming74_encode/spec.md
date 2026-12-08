Write a synthesizable Verilog module named `hamming74_encode`, a Hamming(7,4) encoder.

Ports:
- input  [3:0] d
- output [6:0] c

Behaviour (purely combinational). Codeword bit c[k] sits at Hamming position k+1, with this layout:

| c[0] | c[1] | c[2] | c[3] | c[4] | c[5] | c[6] |
|------|------|------|------|------|------|------|
| p1   | p2   | d[0] | p4   | d[1] | d[2] | d[3] |

with even parity bits p1 = d[0]^d[1]^d[3], p2 = d[0]^d[2]^d[3], p4 = d[1]^d[2]^d[3].
