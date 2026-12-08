module stage_d13aa8 (
    input [15:0] a,
    input [2:0] b,
    output [15:0] q
);
  assign q = {a[15:6], b[2:0], a[2:0]};
endmodule
