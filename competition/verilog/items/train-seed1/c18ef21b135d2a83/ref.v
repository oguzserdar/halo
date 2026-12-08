module logic_5fc0c1 (
    input [5:0] crc_in,
    input data,
    output reg [5:0] crc_out
);
  reg fb;
  always @* begin
    crc_out = crc_in;
    begin
      fb = crc_out[0] ^ data;
      crc_out = {1'b0, crc_out[5:1]};
      if (fb) crc_out = crc_out ^ 6'b110101;
    end
  end
endmodule
