module logic_b39536 (
    input clk,
    input clr_n,
    input ce,
    output reg [9:0] value
);
  wire fb = value[0] ^ value[2] ^ value[3] ^ value[5];
  always @(posedge clk) begin
    if (!clr_n) value <= 10'd348;
    else if (ce) value <= {fb, value[9:1]};
  end
endmodule
