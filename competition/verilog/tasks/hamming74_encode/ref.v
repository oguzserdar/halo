module hamming74_encode (
  input  [3:0] d,
  output [6:0] c
);
  assign c[0] = d[0] ^ d[1] ^ d[3];
  assign c[1] = d[0] ^ d[2] ^ d[3];
  assign c[2] = d[0];
  assign c[3] = d[1] ^ d[2] ^ d[3];
  assign c[4] = d[1];
  assign c[5] = d[2];
  assign c[6] = d[3];
endmodule
