module logic_37a41c (
    input clk,
    input reset,
    input enable,
    output reg [3:0] value,
    output tick
);
  wire last = (value == 4'd8);
  always @(posedge clk) begin
    if (reset) begin value <= 4'd0; end
    else begin
      if (enable) value <= last ? 4'd0 : value + 1'b1;
    end
  end
  assign tick = last;
endmodule
