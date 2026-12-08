module core_464344 (
    input [3:0] data,
    output [7:0] code
);
  assign code = {
    (data[0] ^ data[1] ^ data[2]),
    (data[0] ^ data[1] ^ data[3]),
    (data[0] ^ data[2] ^ data[3]),
    (data[0]),
    (data[1] ^ data[2] ^ data[3]),
    (data[1]),
    (data[2]),
    (data[3])
  };
endmodule
