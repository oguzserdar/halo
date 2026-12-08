module engine_43dc04 (
    input [6:0] lhs,
    input [6:0] rhs,
    output is_ne,
    output is_lt,
    output is_gt
);
  wire [7:0] w_diff = {1'b0, lhs} - {1'b0, rhs};
  wire w_lt = w_diff[7];
  wire w_eq = (lhs == rhs);
  assign is_ne = !w_eq;
  assign is_lt = w_lt;
  assign is_gt = !(w_lt | w_eq);
endmodule
