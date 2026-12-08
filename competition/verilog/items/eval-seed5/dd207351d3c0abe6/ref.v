module block_f401ad (
    input [30:0] rx,
    output [25:0] d,
    output corr
);
  wire [4:0] s;
  assign s[0] = rx[0] ^ rx[2] ^ rx[4] ^ rx[6] ^ rx[8] ^ rx[10] ^ rx[12] ^ rx[14] ^ rx[16] ^ rx[18] ^ rx[20] ^ rx[22] ^ rx[24] ^ rx[26] ^ rx[28] ^ rx[30];
  assign s[1] = rx[1] ^ rx[2] ^ rx[5] ^ rx[6] ^ rx[9] ^ rx[10] ^ rx[13] ^ rx[14] ^ rx[17] ^ rx[18] ^ rx[21] ^ rx[22] ^ rx[25] ^ rx[26] ^ rx[29] ^ rx[30];
  assign s[2] = rx[3] ^ rx[4] ^ rx[5] ^ rx[6] ^ rx[11] ^ rx[12] ^ rx[13] ^ rx[14] ^ rx[19] ^ rx[20] ^ rx[21] ^ rx[22] ^ rx[27] ^ rx[28] ^ rx[29] ^ rx[30];
  assign s[3] = rx[7] ^ rx[8] ^ rx[9] ^ rx[10] ^ rx[11] ^ rx[12] ^ rx[13] ^ rx[14] ^ rx[23] ^ rx[24] ^ rx[25] ^ rx[26] ^ rx[27] ^ rx[28] ^ rx[29] ^ rx[30];
  assign s[4] = rx[15] ^ rx[16] ^ rx[17] ^ rx[18] ^ rx[19] ^ rx[20] ^ rx[21] ^ rx[22] ^ rx[23] ^ rx[24] ^ rx[25] ^ rx[26] ^ rx[27] ^ rx[28] ^ rx[29] ^ rx[30];
  assign d = {
    (rx[30] ^ (s == 5'd31)),
    (rx[29] ^ (s == 5'd30)),
    (rx[28] ^ (s == 5'd29)),
    (rx[27] ^ (s == 5'd28)),
    (rx[26] ^ (s == 5'd27)),
    (rx[25] ^ (s == 5'd26)),
    (rx[24] ^ (s == 5'd25)),
    (rx[23] ^ (s == 5'd24)),
    (rx[22] ^ (s == 5'd23)),
    (rx[21] ^ (s == 5'd22)),
    (rx[20] ^ (s == 5'd21)),
    (rx[19] ^ (s == 5'd20)),
    (rx[18] ^ (s == 5'd19)),
    (rx[17] ^ (s == 5'd18)),
    (rx[16] ^ (s == 5'd17)),
    (rx[14] ^ (s == 5'd15)),
    (rx[13] ^ (s == 5'd14)),
    (rx[12] ^ (s == 5'd13)),
    (rx[11] ^ (s == 5'd12)),
    (rx[10] ^ (s == 5'd11)),
    (rx[9] ^ (s == 5'd10)),
    (rx[8] ^ (s == 5'd9)),
    (rx[6] ^ (s == 5'd7)),
    (rx[5] ^ (s == 5'd6)),
    (rx[4] ^ (s == 5'd5)),
    (rx[2] ^ (s == 5'd3))
  };
  assign corr = |s;
endmodule
