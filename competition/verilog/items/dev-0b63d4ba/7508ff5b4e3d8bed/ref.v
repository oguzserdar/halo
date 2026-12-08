module logic_566535 (
    input [10:0] data,
    output [15:0] code
);
  assign code = {
    (data[0] ^ data[1] ^ data[2] ^ data[4] ^ data[5] ^ data[7] ^ data[10]),
    (data[0] ^ data[1] ^ data[3] ^ data[4] ^ data[6] ^ data[8] ^ data[10]),
    (data[0] ^ data[2] ^ data[3] ^ data[5] ^ data[6] ^ data[9] ^ data[10]),
    (data[0]),
    (data[1] ^ data[2] ^ data[3] ^ data[7] ^ data[8] ^ data[9] ^ data[10]),
    (data[1]),
    (data[2]),
    (data[3]),
    (data[4] ^ data[5] ^ data[6] ^ data[7] ^ data[8] ^ data[9] ^ data[10]),
    (data[4]),
    (data[5]),
    (data[6]),
    (data[7]),
    (data[8]),
    (data[9]),
    (data[10])
  };
endmodule
