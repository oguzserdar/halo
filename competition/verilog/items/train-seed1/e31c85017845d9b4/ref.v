module cell_1b55b7 (
    input [2:0] x,
    input [2:0] y,
    output is_lt,
    output is_le,
    output is_ge
);
  wire [3:0] w_diff = {x[2], x} - {y[2], y};
  wire w_lt = w_diff[3];
  wire w_eq = (x == y);
  assign is_lt = w_lt;
  assign is_le = w_lt | w_eq;
  assign is_ge = !w_lt;
endmodule
