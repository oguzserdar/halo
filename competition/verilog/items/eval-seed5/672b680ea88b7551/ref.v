module engine_3aa4d4 (
    input [6:0] word,
    output [3:0] msg,
    output fix
);
  wire [2:0] s;
  assign s[0] = word[6] ^ word[4] ^ word[2] ^ word[0];
  assign s[1] = word[5] ^ word[4] ^ word[1] ^ word[0];
  assign s[2] = word[3] ^ word[2] ^ word[1] ^ word[0];
  assign msg = {
    (word[4] ^ (s == 3'd3)),
    (word[2] ^ (s == 3'd5)),
    (word[1] ^ (s == 3'd6)),
    (word[0] ^ (s == 3'd7))
  };
  assign fix = |s;
endmodule
