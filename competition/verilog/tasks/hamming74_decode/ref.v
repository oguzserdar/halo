module hamming74_decode (
  input  [6:0] c,
  output [3:0] d,
  output err,
  output [2:0] syn
);
  assign syn[0] = c[0] ^ c[2] ^ c[4] ^ c[6];
  assign syn[1] = c[1] ^ c[2] ^ c[5] ^ c[6];
  assign syn[2] = c[3] ^ c[4] ^ c[5] ^ c[6];
  assign err = |syn;
  wire [6:0] flip = err ? (7'd1 << (syn - 3'd1)) : 7'd0;
  wire [6:0] fixed = c ^ flip;
  assign d = {fixed[6], fixed[5], fixed[4], fixed[2]};
endmodule
