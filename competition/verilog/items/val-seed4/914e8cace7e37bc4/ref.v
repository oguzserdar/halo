module engine_c755b1 (
    input [7:0] word,
    output [7:0] out
);
  assign out = {{4{word[5]}}, word[5:2]};
endmodule
