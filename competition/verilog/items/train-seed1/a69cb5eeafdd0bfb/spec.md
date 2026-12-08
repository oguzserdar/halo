Write a synthesizable Verilog module named `cell_e04b6c`.

Ports:
- input  [3:0]  a
- input  [1:0]  k
- output [3:0]  q

No clock; the output follows the inputs. `k` (unsigned, 0 to 3) selects the amount. `q` is `a`, read as a two's-complement number, shifted right by `k` positions (an arithmetic shift): every vacated high bit receives a copy of the sign bit `a[3]`, and bits shifted out of bit 0 are lost. Worked example: a = 4'b1101, k = 3 -> q = 4'b1111.
