module core_723d6b (
    input [3:0] lhs,
    input [3:0] rhs,
    output eq,
    output le,
    output gt
);
  wire [4:0] w_diff = {lhs[3], lhs} - {rhs[3], rhs};
  wire w_lt = w_diff[4];
  wire w_eq = (lhs == rhs);
  assign eq = w_eq;
  assign le = w_lt | w_eq;
  assign gt = !(w_lt | w_eq);
endmodule
