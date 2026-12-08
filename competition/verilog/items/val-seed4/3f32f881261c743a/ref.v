module block_97f2bb (
    input [11:0] word,
    output [11:0] out
);
  assign out = {{4{word[9]}}, word[9:2]};
endmodule
