module stage_a01ceb (
    input [9:0] a,
    output [4:0] m
);
  assign m = ($signed(a) % 10'sd9);
endmodule
