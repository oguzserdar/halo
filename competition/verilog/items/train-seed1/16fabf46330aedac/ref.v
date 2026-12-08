module engine_7aa74a (
    input [4:0] lhs,
    input [4:0] rhs,
    output less_eq,
    output greater,
    output greater_eq
);
  wire [5:0] w_diff = {1'b0, lhs} - {1'b0, rhs};
  wire w_lt = w_diff[5];
  wire w_eq = (lhs == rhs);
  assign less_eq = w_lt | w_eq;
  assign greater = !(w_lt | w_eq);
  assign greater_eq = !w_lt;
endmodule
