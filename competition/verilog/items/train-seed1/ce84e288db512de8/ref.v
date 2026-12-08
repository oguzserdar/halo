module unit_91d6e2 (
    input [2:0] lhs,
    input [2:0] rhs,
    output less,
    output less_eq,
    output greater_eq
);
  wire [3:0] w_diff = {1'b0, lhs} - {1'b0, rhs};
  wire w_lt = w_diff[3];
  wire w_eq = (lhs == rhs);
  assign less = w_lt;
  assign less_eq = w_lt | w_eq;
  assign greater_eq = !w_lt;
endmodule
