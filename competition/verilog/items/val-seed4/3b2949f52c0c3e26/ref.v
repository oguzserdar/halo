module block_c0fd4b (
    input [12:0] a,
    input [9:0] b,
    output [12:0] q
);
  assign q = {a[12:12], b[9:0], a[1:0]};
endmodule
