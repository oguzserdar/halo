module core_e73761 (
    input [4:0] a,
    input [2:0] k,
    output [4:0] q
);
  wire [2:0] r = k;
  wire [14:0] d = {{10{1'b0}}, a} >> r;
  assign q = d[4:0];
endmodule
