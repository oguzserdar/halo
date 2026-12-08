module block_93d5d2 (
    input [6:0] x,
    input [6:0] y,
    output f_ne,
    output f_le
);
  wire [7:0] w_diff = {1'b0, x} - {1'b0, y};
  wire w_lt = w_diff[7];
  wire w_eq = (x == y);
  assign f_ne = !w_eq;
  assign f_le = w_lt | w_eq;
endmodule
