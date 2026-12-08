module stage_7a25fb (
    input [7:0] a,
    output [2:0] m
);
  assign m = ($signed(a) % 8'sd3);
endmodule
