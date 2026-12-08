module engine_4d8b0e (
    input [6:0] lhs,
    input [6:0] rhs,
    output lt,
    output le,
    output gt
);
  wire [7:0] w_diff = {lhs[6], lhs} - {rhs[6], rhs};
  wire w_lt = w_diff[7];
  wire w_eq = (lhs == rhs);
  assign lt = w_lt;
  assign le = w_lt | w_eq;
  assign gt = !(w_lt | w_eq);
endmodule
