module block_ca3bfd (
    input clk,
    input reset,
    input enable,
    output reg [2:0] value,
    output tick
);
  wire last = (value == 3'd0);
  always @(posedge clk) begin
    if (reset) begin value <= 3'd6; end
    else begin
      if (enable) value <= last ? 3'd6 : value - 1'b1;
    end
  end
  assign tick = last;
endmodule
