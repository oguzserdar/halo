module logic_7b001a (
    input [5:0] crc_in,
    input [3:0] data,
    output reg [5:0] crc_out
);
  integer i;
  reg fb;
  always @* begin
    crc_out = crc_in;
    for (i = 3; i >= 0; i = i - 1) begin
      fb = crc_out[5] ^ data[i];
      crc_out = {crc_out[4:0], 1'b0};
      if (fb) crc_out = crc_out ^ 6'b101111;
    end
  end
endmodule
