module block_b8702a (
    input [4:0] data,
    input [2:0] amt,
    output [4:0] out
);
  wire [2:0] r = amt;
  wire [9:0] d = {data, {5{1'b0}}} << r;
  assign out = d[9:5];
endmodule
