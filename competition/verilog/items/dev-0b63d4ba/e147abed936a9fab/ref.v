module stage_ce25a8 (
    input [3:0] x,
    output [3:0] z
);
  assign z = {
    (x[3]),
    (x[2] ^ x[3]),
    (x[1] ^ x[2]),
    (x[0] ^ x[1])
  };
endmodule
