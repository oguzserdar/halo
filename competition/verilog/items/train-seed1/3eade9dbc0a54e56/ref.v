module engine_69434e (
    input [2:0] x,
    input [2:0] y,
    output is_ne,
    output is_gt
);
  wire [3:0] w_diff = {x[2], x} - {y[2], y};
  wire w_lt = w_diff[3];
  wire w_eq = (x == y);
  assign is_ne = !w_eq;
  assign is_gt = !(w_lt | w_eq);
endmodule
