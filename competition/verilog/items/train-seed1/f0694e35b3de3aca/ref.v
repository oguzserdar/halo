module unit_e3fb75 (
    input [3:0] a,
    input [3:0] b,
    output lt,
    output le,
    output ge
);
  wire [4:0] w_diff = {1'b0, a} - {1'b0, b};
  wire w_lt = w_diff[4];
  wire w_eq = (a == b);
  assign lt = w_lt;
  assign le = w_lt | w_eq;
  assign ge = !w_lt;
endmodule
