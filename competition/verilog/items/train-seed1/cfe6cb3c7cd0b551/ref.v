module cell_7eacb8 (
    input [6:0] a,
    input [6:0] b,
    output gt,
    output ge
);
  wire [7:0] w_diff = {1'b0, a} - {1'b0, b};
  wire w_lt = w_diff[7];
  wire w_eq = (a == b);
  assign gt = !(w_lt | w_eq);
  assign ge = !w_lt;
endmodule
