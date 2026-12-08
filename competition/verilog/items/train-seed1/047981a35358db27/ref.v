module path_c65e34 (
    input [5:0] a,
    input [5:0] b,
    output ne,
    output lt,
    output ge
);
  wire [6:0] w_diff = {1'b0, a} - {1'b0, b};
  wire w_lt = w_diff[6];
  wire w_eq = (a == b);
  assign ne = !w_eq;
  assign lt = w_lt;
  assign ge = !w_lt;
endmodule
