module block_c449e6 (
    input clk,
    input clr_n,
    input ce,
    output reg [7:0] value
);
  always @(posedge clk) begin
    if (!clr_n) value <= 8'd144;
    else if (ce) value <= {value[6:0], value[7]} ^ ({8{value[7]}} & 8'b00000010);
  end
endmodule
