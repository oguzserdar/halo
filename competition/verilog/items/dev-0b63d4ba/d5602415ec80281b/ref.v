module core_2c2755 (
    input [15:0] code,
    output [10:0] data,
    output err,
    output ded
);
  wire [3:0] s;
  assign s[0] = code[1] ^ code[3] ^ code[5] ^ code[7] ^ code[9] ^ code[11] ^ code[13] ^ code[15];
  assign s[1] = code[2] ^ code[3] ^ code[6] ^ code[7] ^ code[10] ^ code[11] ^ code[14] ^ code[15];
  assign s[2] = code[4] ^ code[5] ^ code[6] ^ code[7] ^ code[12] ^ code[13] ^ code[14] ^ code[15];
  assign s[3] = code[8] ^ code[9] ^ code[10] ^ code[11] ^ code[12] ^ code[13] ^ code[14] ^ code[15];
  wire odd = ^code;
  assign data = {
    (code[3] ^ (odd & (s == 4'd3))),
    (code[5] ^ (odd & (s == 4'd5))),
    (code[6] ^ (odd & (s == 4'd6))),
    (code[7] ^ (odd & (s == 4'd7))),
    (code[9] ^ (odd & (s == 4'd9))),
    (code[10] ^ (odd & (s == 4'd10))),
    (code[11] ^ (odd & (s == 4'd11))),
    (code[12] ^ (odd & (s == 4'd12))),
    (code[13] ^ (odd & (s == 4'd13))),
    (code[14] ^ (odd & (s == 4'd14))),
    (code[15] ^ (odd & (s == 4'd15)))
  };
  assign err = odd;
  assign ded = !odd & (|s);
endmodule
