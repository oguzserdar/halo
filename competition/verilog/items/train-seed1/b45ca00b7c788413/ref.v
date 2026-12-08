module core_cb955f (
    input [6:0] x,
    input [2:0] s,
    output [6:0] y
);
  wire [2:0] r = s;
  wire [20:0] d = {{14{x[6]}}, x} >> r;
  assign y = d[6:0];
endmodule
