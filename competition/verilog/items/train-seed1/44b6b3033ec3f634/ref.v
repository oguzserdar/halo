module stage_74c35f (
    input [5:0] a,
    input [2:0] k,
    output [5:0] q
);
  wire [2:0] r = (k >= 3'd6) ? k - 3'd6 : k;
  wire [11:0] d = {a, a} >> r;
  assign q = d[5:0];
endmodule
