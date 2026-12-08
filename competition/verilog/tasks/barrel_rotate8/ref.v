module barrel_rotate8 (
  input  [7:0] data,
  input  [2:0] amt,
  input        dir,
  output [7:0] y
);
  wire [15:0] dbl = {data, data};
  wire [15:0] left = dbl << amt;
  wire [15:0] right = dbl >> amt;
  assign y = dir ? right[7:0] : left[15:8];
endmodule
