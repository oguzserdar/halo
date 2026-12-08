module logic_e2d8dc (
    input [15:0] c_in,
    output [10:0] d_out,
    output se,
    output de
);
  wire [3:0] s;
  assign s[0] = c_in[14] ^ c_in[12] ^ c_in[10] ^ c_in[8] ^ c_in[6] ^ c_in[4] ^ c_in[2] ^ c_in[0];
  assign s[1] = c_in[13] ^ c_in[12] ^ c_in[9] ^ c_in[8] ^ c_in[5] ^ c_in[4] ^ c_in[1] ^ c_in[0];
  assign s[2] = c_in[11] ^ c_in[10] ^ c_in[9] ^ c_in[8] ^ c_in[3] ^ c_in[2] ^ c_in[1] ^ c_in[0];
  assign s[3] = c_in[7] ^ c_in[6] ^ c_in[5] ^ c_in[4] ^ c_in[3] ^ c_in[2] ^ c_in[1] ^ c_in[0];
  wire odd = ^c_in;
  assign d_out = {
    (c_in[0] ^ (odd & (s == 4'd15))),
    (c_in[1] ^ (odd & (s == 4'd14))),
    (c_in[2] ^ (odd & (s == 4'd13))),
    (c_in[3] ^ (odd & (s == 4'd12))),
    (c_in[4] ^ (odd & (s == 4'd11))),
    (c_in[5] ^ (odd & (s == 4'd10))),
    (c_in[6] ^ (odd & (s == 4'd9))),
    (c_in[8] ^ (odd & (s == 4'd7))),
    (c_in[9] ^ (odd & (s == 4'd6))),
    (c_in[10] ^ (odd & (s == 4'd5))),
    (c_in[12] ^ (odd & (s == 4'd3)))
  };
  assign se = odd;
  assign de = !odd & (|s);
endmodule
