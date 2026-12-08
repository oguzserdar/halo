module stage_db8f43 (
    input [25:0] data,
    output [30:0] code
);
  assign code = {
    (data[0] ^ data[1] ^ data[3] ^ data[4] ^ data[6] ^ data[8] ^ data[10] ^ data[11] ^ data[13] ^ data[15] ^ data[17] ^ data[19] ^ data[21] ^ data[23] ^ data[25]),
    (data[0] ^ data[2] ^ data[3] ^ data[5] ^ data[6] ^ data[9] ^ data[10] ^ data[12] ^ data[13] ^ data[16] ^ data[17] ^ data[20] ^ data[21] ^ data[24] ^ data[25]),
    (data[0]),
    (data[1] ^ data[2] ^ data[3] ^ data[7] ^ data[8] ^ data[9] ^ data[10] ^ data[14] ^ data[15] ^ data[16] ^ data[17] ^ data[22] ^ data[23] ^ data[24] ^ data[25]),
    (data[1]),
    (data[2]),
    (data[3]),
    (data[4] ^ data[5] ^ data[6] ^ data[7] ^ data[8] ^ data[9] ^ data[10] ^ data[18] ^ data[19] ^ data[20] ^ data[21] ^ data[22] ^ data[23] ^ data[24] ^ data[25]),
    (data[4]),
    (data[5]),
    (data[6]),
    (data[7]),
    (data[8]),
    (data[9]),
    (data[10]),
    (data[11] ^ data[12] ^ data[13] ^ data[14] ^ data[15] ^ data[16] ^ data[17] ^ data[18] ^ data[19] ^ data[20] ^ data[21] ^ data[22] ^ data[23] ^ data[24] ^ data[25]),
    (data[11]),
    (data[12]),
    (data[13]),
    (data[14]),
    (data[15]),
    (data[16]),
    (data[17]),
    (data[18]),
    (data[19]),
    (data[20]),
    (data[21]),
    (data[22]),
    (data[23]),
    (data[24]),
    (data[25])
  };
endmodule
