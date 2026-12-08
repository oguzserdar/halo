module block_ad129e (
    input [14:0] a,
    output [5:0] q
);
  assign q = a[6:1];
endmodule
