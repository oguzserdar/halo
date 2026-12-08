module core_69bfee (
    input [4:0] lhs,
    input [4:0] rhs,
    output ne,
    output gt
);
  wire [5:0] w_diff = {1'b0, lhs} - {1'b0, rhs};
  wire w_lt = w_diff[5];
  wire w_eq = (lhs == rhs);
  assign ne = !w_eq;
  assign gt = !(w_lt | w_eq);
endmodule
