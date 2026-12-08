module unit_8d87cc (
    input [3:0] a,
    input [1:0] k,
    output [3:0] q
);
  wire [1:0] r = k;
  wire [7:0] d = {a, a} >> r;
  assign q = d[3:0];
endmodule
