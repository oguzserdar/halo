module path_a06c79 (
    input [2:0] x,
    input [2:0] y,
    output is_lt,
    output is_gt
);
  wire [3:0] w_diff = {1'b0, x} - {1'b0, y};
  wire w_lt = w_diff[3];
  wire w_eq = (x == y);
  assign is_lt = w_lt;
  assign is_gt = !(w_lt | w_eq);
endmodule
