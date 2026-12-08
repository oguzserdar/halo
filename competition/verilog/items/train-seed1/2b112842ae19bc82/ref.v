module stage_aab1b8 (
    input [3:0] lhs,
    input [3:0] rhs,
    output f_le,
    output f_ge
);
  wire [4:0] w_diff = {1'b0, lhs} - {1'b0, rhs};
  wire w_lt = w_diff[4];
  wire w_eq = (lhs == rhs);
  assign f_le = w_lt | w_eq;
  assign f_ge = !w_lt;
endmodule
