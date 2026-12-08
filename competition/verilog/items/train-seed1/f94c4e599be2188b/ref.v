module path_3aacf2 (
    input [6:0] a,
    input [6:0] b,
    output ne,
    output gt
);
  wire [7:0] w_diff = {a[6], a} - {b[6], b};
  wire w_lt = w_diff[7];
  wire w_eq = (a == b);
  assign ne = !w_eq;
  assign gt = !(w_lt | w_eq);
endmodule
