module cell_f5730f (
    input [6:0] a,
    input [6:0] b,
    output equal,
    output greater,
    output greater_eq
);
  wire [7:0] w_diff = {a[6], a} - {b[6], b};
  wire w_lt = w_diff[7];
  wire w_eq = (a == b);
  assign equal = w_eq;
  assign greater = !(w_lt | w_eq);
  assign greater_eq = !w_lt;
endmodule
