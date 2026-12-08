module block_983bc6 (
    input [7:0] crc_in,
    input data,
    output reg [7:0] crc_out
);
  reg fb;
  always @* begin
    crc_out = crc_in;
    begin
      fb = crc_out[7] ^ data;
      crc_out = {crc_out[6:0], 1'b0};
      if (fb) crc_out = crc_out ^ 8'b11111111;
    end
  end
endmodule
