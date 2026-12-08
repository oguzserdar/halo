module logic_94566b (
    input [6:0] code,
    output [3:0] data,
    output err
);
  wire [2:0] s;
  assign s[0] = code[0] ^ code[2] ^ code[4] ^ code[6];
  assign s[1] = code[1] ^ code[2] ^ code[5] ^ code[6];
  assign s[2] = code[3] ^ code[4] ^ code[5] ^ code[6];
  assign data = {
    (code[6] ^ (s == 3'd7)),
    (code[5] ^ (s == 3'd6)),
    (code[4] ^ (s == 3'd5)),
    (code[2] ^ (s == 3'd3))
  };
  assign err = |s;
endmodule
