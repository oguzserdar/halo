module block_fe8f8f (
    input [7:0] lhs,
    input [7:0] rhs,
    output equal,
    output greater,
    output greater_eq
);
  wire [8:0] w_diff = {lhs[7], lhs} - {rhs[7], rhs};
  wire w_lt = w_diff[8];
  wire w_eq = (lhs == rhs);
  assign equal = w_eq;
  assign greater = !(w_lt | w_eq);
  assign greater_eq = !w_lt;
endmodule
