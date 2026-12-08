module engine_f9f6c6 (
    input [5:0] crc_in,
    input [1:0] data,
    output reg [5:0] crc_out
);
  integer i;
  reg fb;
  always @* begin
    crc_out = crc_in;
    for (i = 0; i < 2; i = i + 1) begin
      fb = crc_out[0] ^ data[i];
      crc_out = {1'b0, crc_out[5:1]};
      if (fb) crc_out = crc_out ^ 6'b110000;
    end
  end
endmodule
