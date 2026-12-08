module cell_6e003a (
    input [2:0] lhs,
    input [2:0] rhs,
    output f_eq,
    output f_gt,
    output f_ge
);
  wire [3:0] w_diff = {1'b0, lhs} - {1'b0, rhs};
  wire w_lt = w_diff[3];
  wire w_eq = (lhs == rhs);
  assign f_eq = w_eq;
  assign f_gt = !(w_lt | w_eq);
  assign f_ge = !w_lt;
endmodule
