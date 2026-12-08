module cell_94f44b (
    input [3:0] data,
    output [6:0] code
);
  assign code = {
    (data[0]),
    (data[1]),
    (data[2]),
    (data[0] ^ data[1] ^ data[2]),
    (data[3]),
    (data[0] ^ data[1] ^ data[3]),
    (data[0] ^ data[2] ^ data[3])
  };
endmodule
