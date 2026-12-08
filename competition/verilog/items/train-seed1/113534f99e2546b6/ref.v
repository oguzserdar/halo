module block_5e3f11 (
    input clk,
    input clr,
    input ce,
    input wr,
    input [4:0] d,
    output reg [4:0] value
);
  always @(posedge clk) begin
    if (clr) value <= 5'd23;
    else if (wr) value <= d;
    else if (ce) value <= {value[3:0], value[4]} ^ ({5{value[4]}} & 5'b00100);
  end
endmodule
