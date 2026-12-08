module core_8eb0f8 (
    input [5:0] data,
    input [2:0] amt,
    output [5:0] out
);
  wire [2:0] r = (amt >= 3'd6) ? amt - 3'd6 : amt;
  wire [11:0] d = {data, data} << r;
  assign out = d[11:6];
endmodule
