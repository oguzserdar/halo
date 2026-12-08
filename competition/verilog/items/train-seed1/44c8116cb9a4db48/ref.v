module block_27de31 (
    input [6:0] lhs,
    input [6:0] rhs,
    output eq,
    output lt,
    output ge
);
  wire [7:0] w_diff = {lhs[6], lhs} - {rhs[6], rhs};
  wire w_lt = w_diff[7];
  wire w_eq = (lhs == rhs);
  assign eq = w_eq;
  assign lt = w_lt;
  assign ge = !w_lt;
endmodule
