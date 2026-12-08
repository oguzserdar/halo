module logic_7c76fc (
    input [13:0] word,
    output [8:0] out
);
  assign out = word[12:4];
endmodule
