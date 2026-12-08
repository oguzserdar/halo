module cell_e04b6c (
    input [3:0] a,
    input [1:0] k,
    output [3:0] q
);
  wire [1:0] r = k;
  wire [11:0] d = {{8{a[3]}}, a} >> r;
  assign q = d[3:0];
endmodule
