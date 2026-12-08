module stage_58f538 (
    input [6:0] a,
    input [2:0] k,
    output [6:0] q
);
  wire [2:0] r = (k >= 3'd7) ? k - 3'd7 : k;
  wire [13:0] d = {a, a} << r;
  assign q = d[13:7];
endmodule
