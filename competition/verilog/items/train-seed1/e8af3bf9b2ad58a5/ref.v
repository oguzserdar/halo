module block_925cad (
    input [2:0] lhs,
    input [2:0] rhs,
    output le,
    output gt,
    output ge
);
  wire [3:0] w_diff = {1'b0, lhs} - {1'b0, rhs};
  wire w_lt = w_diff[3];
  wire w_eq = (lhs == rhs);
  assign le = w_lt | w_eq;
  assign gt = !(w_lt | w_eq);
  assign ge = !w_lt;
endmodule
