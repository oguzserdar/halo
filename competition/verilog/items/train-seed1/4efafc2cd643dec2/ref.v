module path_63f9db (
    input [5:0] data,
    input [2:0] amt,
    output [5:0] out
);
  wire [2:0] r = amt;
  wire [11:0] d = {data, {6{1'b0}}} << r;
  assign out = d[11:6];
endmodule
