module unit_0cd16b (
    input [6:0] x,
    input [6:0] y,
    output is_eq,
    output is_le
);
  wire [7:0] w_diff = {x[6], x} - {y[6], y};
  wire w_lt = w_diff[7];
  wire w_eq = (x == y);
  assign is_eq = w_eq;
  assign is_le = w_lt | w_eq;
endmodule
