module logic_dad806 (
    input [8:0] a,
    output [3:0] q
);
  assign q = a[7:4];
endmodule
