module stage_11b06e (
    input clk,
    input clr_n,
    input ce,
    output reg [9:0] value
);
  wire fb = value[0] ^ value[1] ^ value[8] ^ value[9];
  always @(posedge clk) begin
    if (!clr_n) value <= 10'd928;
    else if (ce) value <= {fb, value[9:1]};
  end
endmodule
