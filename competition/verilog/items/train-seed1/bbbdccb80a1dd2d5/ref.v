module path_18917d (
    input [5:0] data,
    input [2:0] amt,
    output [5:0] out
);
  wire [2:0] r = amt;
  wire [17:0] d = {{12{1'b0}}, data} >> r;
  assign out = d[5:0];
endmodule
