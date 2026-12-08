module engine_eb8e6a (
    input [7:0] din,
    input [2:0] sh,
    output [7:0] dout
);
  wire [2:0] r = sh;
  wire [23:0] d = {{16{din[7]}}, din} >> r;
  assign dout = d[7:0];
endmodule
