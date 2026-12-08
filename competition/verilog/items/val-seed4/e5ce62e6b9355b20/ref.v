module engine_a0f85e (
    input [10:0] x,
    output [3:0] r
);
  assign r = (x % 11'd11);
endmodule
