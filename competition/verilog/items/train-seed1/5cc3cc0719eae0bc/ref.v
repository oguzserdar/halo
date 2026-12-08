module cell_a76294 (
    input [6:0] din,
    input [2:0] sh,
    output [6:0] dout
);
  wire [2:0] r = sh;
  wire [20:0] d = {{14{1'b0}}, din} >> r;
  assign dout = d[6:0];
endmodule
