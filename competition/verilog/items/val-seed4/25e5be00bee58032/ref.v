module unit_a905dd (
    input [13:0] a,
    output [13:0] q
);
  assign q = {{12{a[7]}}, a[7:6]};
endmodule
