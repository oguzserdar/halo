module cell_3b1b54 (
    input [7:0] x,
    input [7:0] y,
    output eq,
    output ge
);
  wire [8:0] w_diff = {x[7], x} - {y[7], y};
  wire w_lt = w_diff[8];
  wire w_eq = (x == y);
  assign eq = w_eq;
  assign ge = !w_lt;
endmodule
