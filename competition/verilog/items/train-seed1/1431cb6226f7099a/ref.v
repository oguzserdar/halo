module cell_01cc70 (
    input [2:0] lhs,
    input [2:0] rhs,
    output f_eq,
    output f_le,
    output f_ge
);
  wire [3:0] w_diff = {lhs[2], lhs} - {rhs[2], rhs};
  wire w_lt = w_diff[3];
  wire w_eq = (lhs == rhs);
  assign f_eq = w_eq;
  assign f_le = w_lt | w_eq;
  assign f_ge = !w_lt;
endmodule
