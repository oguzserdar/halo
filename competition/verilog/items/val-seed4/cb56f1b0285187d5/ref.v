module cell_38abdc (
    input [9:0] a,
    output [9:0] q
);
  assign q = {{4{a[8]}}, a[8:3]};
endmodule
