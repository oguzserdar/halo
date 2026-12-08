module logic_dba431 (
    input [5:0] lhs,
    input [5:0] rhs,
    output is_le,
    output is_ge
);
  wire [6:0] w_diff = {lhs[5], lhs} - {rhs[5], rhs};
  wire w_lt = w_diff[6];
  wire w_eq = (lhs == rhs);
  assign is_le = w_lt | w_eq;
  assign is_ge = !w_lt;
endmodule
