module stage_9b0aaf (
    input [8:0] word,
    output [3:0] out
);
  assign out = word[5:2];
endmodule
