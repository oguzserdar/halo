module unit_b242c9 (
    input [4:0] x,
    input [4:0] y,
    output differ,
    output greater_eq
);
  wire [5:0] w_diff = {x[4], x} - {y[4], y};
  wire w_lt = w_diff[5];
  wire w_eq = (x == y);
  assign differ = !w_eq;
  assign greater_eq = !w_lt;
endmodule
