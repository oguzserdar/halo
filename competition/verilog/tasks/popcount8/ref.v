module popcount8 (
  input  [7:0] x,
  output [3:0] n
);
  wire [1:0] s0 = x[0] + x[1];
  wire [1:0] s1 = x[2] + x[3];
  wire [1:0] s2 = x[4] + x[5];
  wire [1:0] s3 = x[6] + x[7];
  wire [2:0] t0 = s0 + s1;
  wire [2:0] t1 = s2 + s3;
  assign n = t0 + t1;
endmodule
