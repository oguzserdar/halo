module stage_cabe54 (
    input clk,
    input clr_n,
    input ce,
    output reg [7:0] value
);
  always @(posedge clk) begin
    if (!clr_n) value <= 8'd164;
    else if (ce) value <= {value[6:0], value[7]} ^ ({8{value[7]}} & 8'b01001000);
  end
endmodule
