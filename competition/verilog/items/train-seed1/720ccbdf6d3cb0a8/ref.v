module unit_42dc75 (
    input [6:0] a,
    input [6:0] b,
    output eq,
    output le,
    output gt
);
  wire [7:0] w_diff = {1'b0, a} - {1'b0, b};
  wire w_lt = w_diff[7];
  wire w_eq = (a == b);
  assign eq = w_eq;
  assign le = w_lt | w_eq;
  assign gt = !(w_lt | w_eq);
endmodule
