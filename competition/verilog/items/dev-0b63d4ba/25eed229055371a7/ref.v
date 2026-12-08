module core_e2c051 (
    input [2:0] x,
    output [2:0] z
);
  assign z = {
    (x[2]),
    (x[1] ^ x[2]),
    (x[0] ^ x[1])
  };
endmodule
