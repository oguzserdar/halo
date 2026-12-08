module logic_3ac933 (
    input [7:0] word,
    output [7:0] out
);
  assign out = {{4{word[6]}}, word[6:3]};
endmodule
