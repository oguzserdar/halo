module logic_73d982 (
    input [15:0] word,
    output [10:0] msg,
    output fix,
    output dbl
);
  wire [3:0] s;
  assign s[0] = word[14] ^ word[12] ^ word[10] ^ word[8] ^ word[6] ^ word[4] ^ word[2] ^ word[0];
  assign s[1] = word[13] ^ word[12] ^ word[9] ^ word[8] ^ word[5] ^ word[4] ^ word[1] ^ word[0];
  assign s[2] = word[11] ^ word[10] ^ word[9] ^ word[8] ^ word[3] ^ word[2] ^ word[1] ^ word[0];
  assign s[3] = word[7] ^ word[6] ^ word[5] ^ word[4] ^ word[3] ^ word[2] ^ word[1] ^ word[0];
  wire odd = ^word;
  assign msg = {
    (word[12] ^ (odd & (s == 4'd3))),
    (word[10] ^ (odd & (s == 4'd5))),
    (word[9] ^ (odd & (s == 4'd6))),
    (word[8] ^ (odd & (s == 4'd7))),
    (word[6] ^ (odd & (s == 4'd9))),
    (word[5] ^ (odd & (s == 4'd10))),
    (word[4] ^ (odd & (s == 4'd11))),
    (word[3] ^ (odd & (s == 4'd12))),
    (word[2] ^ (odd & (s == 4'd13))),
    (word[1] ^ (odd & (s == 4'd14))),
    (word[0] ^ (odd & (s == 4'd15)))
  };
  assign fix = odd;
  assign dbl = !odd & (|s);
endmodule
