module unit_edec86 (
    input [7:0] x,
    input [7:0] y,
    output greater,
    output greater_eq
);
  wire [8:0] w_diff = {x[7], x} - {y[7], y};
  wire w_lt = w_diff[8];
  wire w_eq = (x == y);
  assign greater = !(w_lt | w_eq);
  assign greater_eq = !w_lt;
endmodule
