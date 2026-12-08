module core_06f2c0 (
    input [3:0] a,
    input [1:0] k,
    output [3:0] q
);
  wire [1:0] r = k;
  wire [7:0] d = {a, {4{1'b0}}} << r;
  assign q = d[7:4];
endmodule
