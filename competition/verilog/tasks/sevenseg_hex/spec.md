Write a synthesizable Verilog module named `sevenseg_hex`.

Ports:
- input  [3:0] h
- output [6:0] seg

Behaviour (purely combinational): `seg` drives an active-high seven-segment display with bit order seg = {g, f, e, d, c, b, a}. It must show the hex digit `h` using exactly this table (values in hex):

| h | seg | h | seg |
|---|-----|---|-----|
| 0 | 3F  | 8 | 7F  |
| 1 | 06  | 9 | 6F  |
| 2 | 5B  | A | 77  |
| 3 | 4F  | b | 7C  |
| 4 | 66  | C | 39  |
| 5 | 6D  | d | 5E  |
| 6 | 7D  | E | 79  |
| 7 | 07  | F | 71  |
