module stage_caa2c7 (
    input [12:0] a,
    input [7:0] b,
    output [12:0] q
);
  assign q = {a[12:10], b[7:0], a[1:0]};
endmodule
