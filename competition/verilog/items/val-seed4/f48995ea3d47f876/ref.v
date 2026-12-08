module stage_7b58d1 (
    input [11:0] x,
    output [8:0] y
);
  assign y = x[9:1];
endmodule
