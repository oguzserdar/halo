module engine_d53b11 (
    input [5:0] x,
    input [2:0] s,
    output [5:0] y
);
  wire [2:0] r = s;
  wire [17:0] d = {{12{x[5]}}, x} >> r;
  assign y = d[5:0];
endmodule
