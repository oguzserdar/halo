module core_0e7bf7 (
    input [7:0] x,
    input [2:0] s,
    output [7:0] y
);
  wire [2:0] r = s;
  wire [23:0] d = {{16{1'b0}}, x} >> r;
  assign y = d[7:0];
endmodule
